# 我的記帳本 - Android APK 版 (Python + Flet)

這個版本使用 **Python (Flet)** 開發，可以打包成獨立的 **Android `.apk`**，**完全不需要 Wi-Fi**，資料以 **CSV** 格式直接儲存在手機裡！

## 1. 在電腦上測試預覽
```powershell
cd C:\program-training\my-apps\expense-tracker-mobile
pip install -r requirements.txt
flet run main.py
```

## 2. 打包成 Android `.apk`

### 方法 A：使用 GitHub Actions（最簡單，免安裝 Android SDK）
1. 將 `expense-tracker-mobile` 資料夾上傳到你的 GitHub Repository。
2. 到 GitHub 的 **Actions** 分頁，執行 **Build Android APK** workflow。
3. 完成後，直接下載 Artifacts 裡的 `expense-tracker-apk`（裡面就是 `.apk` 檔案）。
4. 將 `.apk` 傳到 Android 手機並安裝即可離線使用！

### 方法 B：在本機直接打包
需要安裝 **Flutter SDK** 與 **Android SDK**：
```powershell
cd C:\program-training\my-apps\expense-tracker-mobile
flet build apk
```
產出的 `.apk` 位於 `build/apk/app-release.apk`。
