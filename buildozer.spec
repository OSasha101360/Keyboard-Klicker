[app]

# (str) Application name
title = Clicker

# (str) Package name (ASCII letters, digits, and underscores)
package.name = clicker

# (str) Package domain
package.domain = org.example

# (str) Directory containing main.py
source.dir = .

# (list) File extensions included in the application package
source.include_exts = py,png,jpg,kv,atlas,wav,ogg,mp3

# (list) Directories excluded from the application package
source.exclude_dirs = tests,bin,venv,.git,.github,.vscode,.buildozer,.cache,__pycache__

# (str) Application version
version = 0.1.0

# (list) Python dependencies
requirements = python3,kivy

# (str) Screen orientation
orientation = portrait

# (bool) Fullscreen mode
fullscreen = 1

# (list) Android permissions
android.permissions = VIBRATE

# (int) Target Android API
android.api = 35

# (int) Minimum supported Android API
android.minapi = 21

# (int) Minimum API for NDK
android.ndk_api = 21

# (str) Android NDK version
android.ndk = 25b

# (int) Android SDK version
android.sdk = 35

# (str) Android build tools version
android.build_tools_version = 35.0.0

# (bool) Accept SDK licenses automatically
android.accept_sdk_license = True

# (list) ARM architectures
android.archs = arm64-v8a,armeabi-v7a

# (bool) Copy native libraries into lib/<arch>
android.copy_libs = 1

# (bool) Enable AndroidX
android.enable_androidx = True

# Pin python-for-android to a release using Python 3.11 instead of its newer,
# currently incompatible Python 3.14 build environment.
p4a.branch = v2024.01.21
p4a.commit = 957a3e5f8c270f7aa648ba185e5a68c1077a798d

# (str) Directory for generated APK/AAB files
bin_dir = ./bin

[buildozer]

# (int) Log level (0 = quiet, 1 = info, 2 = debug)
log_level = 2

# (int) Warn when running as root
warn_on_root = 1
```[cite: 1]

---

### 2. `.github/workflows/build-apk.yml`

```yaml
name: Build APK (Android ARM / Python 3)

on:
  workflow_dispatch:

jobs:
  build:
    runs-on: ubuntu-22.04
    env:
      JAVA_HOME: /usr/lib/jvm/java-17-openjdk-amd64
      ANDROID_SDK_ROOT: /home/runner/.buildozer/android/platform/android-sdk
      ANDROID_HOME: /home/runner/.buildozer/android/platform/android-sdk
      ANDROIDSDK: /home/runner/.buildozer/android/platform/android-sdk
      VIRTUAL_ENV: ""
      PIP_REQUIRE_VIRTUALENV: "false"
    steps:
      - name: Checkout repo
        uses: actions/checkout@v4
        with:
          clean: true

      - name: Verify project files
        run: |
          test -f "buildozer.spec"
          test -f "main.py"
          test -f "particles.py"
          test -f "clicker.kv"
          test -s "cover.png"
          test -s "lock_icon.png"
          test -s "target.png"
          test -s "switch_cherry_red.png"
          test -s "switch_holy_panda.png"
          test -s "switch_optical_yellow.png"
          test -s "bgm_cyber_loop.ogg"
          test -s "upgrade_chime.wav"
          test -s "click_lvl1_tan.wav"
          test -s "click_lvl2_red.wav"
          test -s "click_lvl3_panda.wav"
          test -s "click_lvl4_yellow.wav"

      - name: Setup Python 3.11
        uses: actions/setup-python@v5
        with:
          python-version: "3.11"

      - name: Install system packages
        run: |
          sudo apt-get update
          sudo apt-get install -y \
            git zip unzip curl openjdk-17-jdk autoconf libtool pkg-config \
            zlib1g-dev libncurses5-dev libncursesw5-dev libtinfo5 cmake \
            libffi-dev libssl-dev automake lld python3-venv python3-pip
          sudo update-java-alternatives -s java-17-openjdk-amd64 || sudo update-alternatives --set java /usr/lib/jvm/java-17-openjdk-amd64/bin/java

      - name: Verify Python 3.11 is active
        run: |
          python3 --version
          which python3
          python3 -m pip --version

      - name: Install Buildozer & Cython
        run: |
          python3 -m pip install --upgrade pip
          python3 -m pip install --upgrade "buildozer==1.5.0" "cython==0.29.36" "setuptools<80" "wheel"

      - name: Install Android SDK & compatibility shim
        run: |
          SDK_ROOT="${{ env.ANDROID_SDK_ROOT }}"
          CMDLINE_DIR="$SDK_ROOT/cmdline-tools/latest"
          SDKMANAGER="$CMDLINE_DIR/bin/sdkmanager"

          mkdir -p "$SDK_ROOT/cmdline-tools"
          if [ ! -x "$SDKMANAGER" ]; then
            curl -fsSL https://dl.google.com/android/repository/commandlinetools-linux-11076708_latest.zip -o /tmp/cmdtools.zip
            rm -rf /tmp/cmdtools
            mkdir -p /tmp/cmdtools
            unzip -q /tmp/cmdtools.zip -d /tmp/cmdtools
            rm -rf "$CMDLINE_DIR"
            mv /tmp/cmdtools/cmdline-tools "$CMDLINE_DIR"
          fi

          mkdir -p "$SDK_ROOT/tools/bin"
          cat > "$SDK_ROOT/tools/bin/sdkmanager" <<'SH'
          #!/usr/bin/env bash
          SDK_ROOT="/home/runner/.buildozer/android/platform/android-sdk"
          exec "$SDK_ROOT/cmdline-tools/latest/bin/sdkmanager" --sdk_root="$SDK_ROOT" "$@"
          SH
          chmod +x "$SDK_ROOT/tools/bin/sdkmanager"

          set +o pipefail
          ( yes || true ) | "$SDKMANAGER" --sdk_root="$SDK_ROOT" --licenses >/dev/null
          ( yes || true ) | "$SDKMANAGER" --sdk_root="$SDK_ROOT" \
            "platform-tools" \
            "platforms;android-35" \
            "build-tools;35.0.0"

      - name: Purge stale caches
        run: |
          rm -rf .buildozer
          rm -rf /home/runner/.buildozer/android/platform/build-*
          rm -rf /home/runner/.buildozer/android/platform/python-for-android
          find . -path "*/.buildozer/*" -name "venv" -type d -exec rm -rf {} + 2>/dev/null || true

      - name: Build debug APK
        env:
          ANDROIDSDK: /home/runner/.buildozer/android/platform/android-sdk
          ANDROIDAPI: "35"
          ANDROIDMINAPI: "21"
        run: |
          unset VIRTUAL_ENV
          buildozer -v android debug

      - name: Upload APK artifact
        uses: actions/upload-artifact@v4
        with:
          name: clicker-arm-android-py3
          path: bin/*.apk
```[cite: 2]

### Что стоит проверить перед запуском
* **Аудио в Kivy:** для воспроизведения `.ogg` и `.wav` на Android в `requirements` обычно хватает `python3,kivy` (через SDL2), но если звук не заиграет, проверь `main.py` — не подключает ли он `ffpyplayer` или `pygame`.
* **Имя пакета и заголовок:** при желании поменяй `title` и `package.name` в `buildozer.spec` (латиница, цифры, без пробелов в `package.name`).
