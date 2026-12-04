"""Provider construction from declarative profiles and exceptional adapters."""

import importlib
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from typing import cast

from modelglot.application.errors import (
    ApplicationUnavailableError,
    UnknownProviderError,
)
from modelglot.config.custom_providers import CustomProviderDefinition
from modelglot.config.provider_catalog import PROVIDER_CATALOG
from modelglot.config.settings import Settings
from modelglot.providers.admission import ProviderAdmissionController
from modelglot.providers.admission_registry import ProviderAdmissionRegistry
from modelglot.providers.base import BaseProvider, ProviderConfig
from modelglot.providers.history_negotiation import HistoryModeCache
from modelglot.providers.openai_chat import (
    OPENAI_CHAT_PROFILES,
    create_openai_chat_provider,
)

from .config import build_provider_config

ProviderFactory = Callable[
    [ProviderConfig, Settings, ProviderAdmissionController, HistoryModeCache | None],
    BaseProvider,
]


@dataclass(frozen=True, slots=True)
class _Implementation:
    """How one built-in provider is constructed."""

    # "package.module:Name", imported when the provider is first prepared.
    target: str
    # Keyword arguments beyond config, admission and history_cache.
    kwargs: Callable[[Settings], Mapping[str, object]] | None = None


def _required_setting(settings: Settings, attr_name: str) -> str:
    value = getattr(settings, attr_name, None)
    if not isinstance(value, str) or not value:
        raise AssertionError(f"Provider config did not validate {attr_name!r}")
    return value


_IMPLEMENTATIONS: dict[str, _Implementation] = {
    "anthropic": _Implementation(
        "modelglot.providers.anthropic:AnthropicProvider",
        lambda settings: {"workspace_id": settings.anthropic_workspace_id},
    ),
    "alibaba_cloud": _Implementation(
        "modelglot.providers.alibaba_cloud:AlibabaCloudProvider"
    ),
    "nvidia_nim": _Implementation("modelglot.providers.nvidia_nim:NvidiaNimProvider"),
    "open_router": _Implementation(
        "modelglot.providers.open_router:OpenRouterProvider"
    ),
    "openai_api": _Implementation("modelglot.providers.openai_api:OpenAIAPIProvider"),
    "mistral": _Implementation("modelglot.providers.mistral:MistralProvider"),
    "kilo": _Implementation("modelglot.providers.kilo:KiloProvider"),
    "deepseek": _Implementation("modelglot.providers.deepseek:DeepSeekProvider"),
    "lmstudio": _Implementation("modelglot.providers.lmstudio:LMStudioProvider"),
    "cloudflare": _Implementation(
        "modelglot.providers.cloudflare:CloudflareProvider",
        lambda settings: {
            "account_id": _required_setting(settings, "cloudflare_account_id")
        },
    ),
    "gemini": _Implementation("modelglot.providers.gemini:GeminiProvider"),
    "vertex": _Implementation(
        "modelglot.providers.vertex:VertexProvider",
        lambda settings: {
            "project_id": _required_setting(settings, "vertex_project_id"),
            "location": settings.vertex_location,
        },
    ),
    "groq": _Implementation("modelglot.providers.groq:GroqProvider"),
    "opencode_zen": _Implementation(
        "modelglot.providers.opencode:create_opencode_provider",
        lambda _: {"provider_id": "opencode_zen"},
    ),
    "opencode_go": _Implementation(
        "modelglot.providers.opencode:create_opencode_provider",
        lambda _: {"provider_id": "opencode_go"},
    ),
}
_INJECTED_PROVIDER_IDS = {"openai", "github_copilot"}


def _load(implementation: _Implementation) -> ProviderFactory:
    module_name, _, name = implementation.target.partition(":")
    target = cast(
        Callable[..., BaseProvider],
        getattr(importlib.import_module(module_name), name),
    )
    kwargs = implementation.kwargs

    def construct(
        config: ProviderConfig,
        settings: Settings,
        admission: ProviderAdmissionController,
        history_cache: HistoryModeCache | None = None,
    ) -> BaseProvider:
        return target(
            config,
            admission=admission,
            history_cache=history_cache,
            **(kwargs(settings) if kwargs is not None else {}),
        )

    return construct


_profiled_ids = set(OPENAI_CHAT_PROFILES)
_implemented_ids = set(_IMPLEMENTATIONS)
_construction_ids = _profiled_ids | _implemented_ids | _INJECTED_PROVIDER_IDS
if (
    _profiled_ids & _implemented_ids
    or _profiled_ids & _INJECTED_PROVIDER_IDS
    or _implemented_ids & _INJECTED_PROVIDER_IDS
    or _construction_ids != set(PROVIDER_CATALOG)
):
    raise AssertionError(
        "Every provider must have exactly one construction owner: "
        f"profiles={_profiled_ids!r} implemented={_implemented_ids!r} "
        f"injected={_INJECTED_PROVIDER_IDS!r} catalog={set(PROVIDER_CATALOG)!r}"
    )


def prepare_provider(
    provider_id: str,
    provider_loaders: Mapping[str, Callable[[], ProviderFactory]],
    custom_definition: CustomProviderDefinition | None = None,
    *,
    api_key_number: int = 1,
) -> Callable[
    [Settings, ProviderAdmissionRegistry, HistoryModeCache | None], BaseProvider
]:
    """Load implementation modules in a worker; return a loop-owned constructor."""

    # The SDK lazily imports these on first client resource access. Keep that
    # work in this loader, before constructing clients on their owner loop.
    importlib.import_module("openai.resources")
    if custom_definition is not None:
        from modelglot.providers.custom import CustomProvider

        from .config import build_custom_provider_config

        def construct_custom(
            settings: Settings,
            admission_registry: ProviderAdmissionRegistry,
            history_cache: HistoryModeCache | None = None,
        ) -> BaseProvider:
            config = build_custom_provider_config(
                custom_definition, settings, api_key_number=api_key_number
            )
            admission = admission_registry.get(provider_id, api_key=config.api_key)
            return CustomProvider(
                config,
                definition=custom_definition,
                admission=admission,
                history_cache=history_cache,
            )

        return construct_custom
    descriptor = PROVIDER_CATALOG.get(provider_id)
    if descriptor is None:
        raise UnknownProviderError.for_provider(provider_id, PROVIDER_CATALOG)
    loader = provider_loaders.get(provider_id)
    implementation = _IMPLEMENTATIONS.get(provider_id)
    if provider_id in _INJECTED_PROVIDER_IDS and loader is None:
        raise ApplicationUnavailableError(
            f"Provider {provider_id!r} is unavailable in this runtime."
        )
    if loader is not None:
        factory = loader()
    elif implementation is not None:
        factory = _load(implementation)
    else:
        factory = None

    def construct(
        settings: Settings,
        admission_registry: ProviderAdmissionRegistry,
        history_cache: HistoryModeCache | None = None,
    ) -> BaseProvider:
        config = build_provider_config(
            descriptor, settings, api_key_number=api_key_number
        )
        admission = admission_registry.get(provider_id, api_key=config.api_key)
        if factory is not None:
            provider = factory(config, settings, admission, history_cache)
            if (
                descriptor.native_messages_passthrough
                and type(provider).stream_native_messages
                is BaseProvider.stream_native_messages
            ):
                raise AssertionError(
                    f"Provider {provider_id!r} lacks native Messages execution"
                )
            return provider
        return create_openai_chat_provider(
            provider_id, config, admission, history_cache
        )

    return construct
