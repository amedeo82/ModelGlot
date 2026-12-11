"""Verified, release-owned pins for optional token-optimization tools."""

RTK_VERSION = "1.2.1"
HEADROOM_VERSION = "0.46.0"
HEADROOM_PACKAGE = f"headroom-ai[mcp]=={HEADROOM_VERSION}"
HEADROOM_INSTALL_COMMAND = (
    f'uv tool install --python 3.13 "headroom-ai[mcp]=={HEADROOM_VERSION}"'
)

RTK_RELEASE_BASE_URL = "https://github.com/rtk-ai/rtk/releases/download"
RTK_ASSETS = {
    "windows-x86_64": (
        "rtk-x86_64-pc-windows-msvc.zip",
        "08671cb746e779c50dc530eec0114a7cd6cbbd1ea4f66c98dd9f0572f5f96c43",
    ),
    "linux-x86_64": (
        "rtk-x86_64-unknown-linux-musl.tar.gz",
        "75f64525711be935657a6b228d929c24bd9d1ab7d640ea374a8b913e5b5bac05",
    ),
    "linux-aarch64": (
        "rtk-aarch64-unknown-linux-gnu.tar.gz",
        "5fd75151feeae2b81b1844fca9889610cc77408361653ef3f95d4b9d3e278f4f",
    ),
    "darwin-x86_64": (
        "rtk-x86_64-apple-darwin.tar.gz",
        "107e272253c0aa36c9c85fbf9dd188bdb58d86c6ba9a85b49122420baf6e4c5c",
    ),
    "darwin-aarch64": (
        "rtk-aarch64-apple-darwin.tar.gz",
        "3bc2a92f1d3e404ef99c200cddcc0f4917d6c4ed5b127a751938a96f57d4ed9a",
    ),
}
