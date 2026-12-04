"""Verified, release-owned pins for optional token-optimization tools."""

RTK_VERSION = "0.44.2"
HEADROOM_VERSION = "0.40.0"
HEADROOM_PACKAGE = f"headroom-ai[mcp]=={HEADROOM_VERSION}"
HEADROOM_INSTALL_COMMAND = (
    f'uv tool install --python 3.13 "headroom-ai[mcp]=={HEADROOM_VERSION}"'
)

RTK_RELEASE_BASE_URL = "https://github.com/rtk-ai/rtk/releases/download"
RTK_ASSETS = {
    "windows-x86_64": (
        "rtk-x86_64-pc-windows-msvc.zip",
        "3a1e114edce9080f8a10663e9c87488363a82f14a5ca8aab2ad416817f89d47c",
    ),
    "linux-x86_64": (
        "rtk-x86_64-unknown-linux-musl.tar.gz",
        "d94cc2a3e57fa534892b5235a726e7eeb7523f205a5f8f48f853bfcae7be7e33",
    ),
    "linux-aarch64": (
        "rtk-aarch64-unknown-linux-gnu.tar.gz",
        "5cd3f7fa2697faf9e5b77a10ce4e699006e02d4752d792f06550697eb4b8e8a9",
    ),
    "darwin-x86_64": (
        "rtk-x86_64-apple-darwin.tar.gz",
        "636f808db86b2cefab7db7dd9393da8b6e4721bb2ffaa0644e3ffa52d3420d81",
    ),
    "darwin-aarch64": (
        "rtk-aarch64-apple-darwin.tar.gz",
        "b7c2218eca538b54e63fa594a8ce58bd3716851b01b3b0dc026515323baf6393",
    ),
}
