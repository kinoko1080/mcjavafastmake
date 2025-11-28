# Minecraft Java Edition Server Manager (CUI)

Dockerを使用してMinecraft Java版サーバーを簡単に構築・管理できるCUIツールです。

## 特徴
- **簡単構築**: サーバーの種類（Vanilla, Forge, Spigot等）、バージョン、ポートなどを対話形式で設定。
- **自動ポート開放**: UPnPを使用してルーターのポートを自動で開放。
- **サーバー管理**: 起動・停止・再起動・ログ確認・コマンド送信が可能。
- **MOD/プラグイン導入**: CUI上から簡単にファイルを追加可能。
- **環境分離**: 仮想環境を使用するため、システム環境を汚しません。

## 必要要件
- Docker Desktop (または Docker Engine)
- Python 3.x

## 使い方

### macOS / Linux
ターミナルで以下を実行してください。
```bash
chmod +x start.sh  # 初回のみ
./start.sh
```

### Windows
`start.bat` をダブルクリックしてください。

## ディレクトリ構成
- `minecraft_data/`: サーバーのデータが保存されます（サーバーごとにフォルダ分けされます）。
