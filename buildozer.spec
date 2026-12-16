[app]
title = AdEc
package.name = adec
package.domain = org.adec.finanzas
source.dir = .
source.include_exts = py,png,jpg,kv,atlas,db
version = 1.0.0
requirements = python3,kivy==2.3.1,sqlite3
orientation = portrait
fullscreen = 0
android.permissions = WRITE_EXTERNAL_STORAGE,READ_EXTERNAL_STORAGE
android.api = 33
android.minapi = 21
android.ndk = 25c
android.buildtoolS_version = 33.0.2

[buildozer]
log_level = 2
warn_on_root = 1
