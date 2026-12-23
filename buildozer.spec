[app]
title = Caderneta de Vendas
package.name = caderneta
package.domain = org.santana
source.dir = .
source.include_exts = py,png,jpg,jpeg,kv,atlas,ttf,txt
source.exclude_dirs = bin,saida,.github,teste,assinatura
source.exclude_patterns = *.db,*.md
version = 1.4

requirements = python3,kivy==2.3.0,sqlite3,pyjnius,android

orientation = portrait
fullscreen = 0
icon.filename = %(source.dir)s/data/icon.png
presplash.filename = %(source.dir)s/data/presplash.png
android.presplash_color = #FFFFFF

# gravar/ler arquivos compartilhados só é necessário em Android 9 ou anterior
android.permissions = (name=android.permission.WRITE_EXTERNAL_STORAGE;maxSdkVersion=28), (name=android.permission.READ_EXTERNAL_STORAGE;maxSdkVersion=32)

android.api = 34
android.minapi = 24
android.ndk = 25b
android.archs = arm64-v8a, armeabi-v7a
android.accept_sdk_license = True
android.allow_backup = True
android.release_artifact = apk
android.debug_artifact = apk

# versão estável e testada do python-for-android
p4a.branch = v2024.01.21

[buildozer]
log_level = 2
warn_on_root = 0
