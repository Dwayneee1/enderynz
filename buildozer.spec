[app]
title = Enderynz
package.name = enderynz
package.domain = org.zirdwayne
source.dir = .
source.include_exts = py,png,jpg,ttf,otf,ogg,mp3,wav,json
source.exclude_dirs = .github,bin,.buildozer
version = 1.0
requirements = python3,pygame
orientation = portrait
fullscreen = 1
android.permissions =
android.api = 33
android.minapi = 21
android.archs = arm64-v8a
android.accept_sdk_license = True
android.sdk_path = /usr/local/lib/android/sdk
android.skip_update = True
p4a.bootstrap = sdl2

[buildozer]
log_level = 2
warn_on_root = 1
