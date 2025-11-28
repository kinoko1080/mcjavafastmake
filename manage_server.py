import questionary
import docker
import os
import sys
import miniupnpc
import subprocess
import shutil

def setup_upnp(port):
    print("\nUPnPを使用してルーターのポート開放を試みています...")
    try:
        upnp = miniupnpc.UPnP()
        upnp.discoverdelay = 200
        upnp.discover()
        upnp.selectigd()
        
        # 外部ポートと内部ポートのマッピングを追加
        # プロトコルはTCP
        external_port = int(port)
        internal_port = int(port)
        lan_ip = upnp.lanaddr
        
        print(f"ルーターが見つかりました: {upnp.externalipaddress()}")
        print(f"ローカルIP: {lan_ip}")
        
        # ポートマッピングの追加
        # addportmapping(external_port, protocol, internal_host, internal_port, description, lease_duration)
        upnp.addportmapping(external_port, 'TCP', lan_ip, internal_port, 'Minecraft Server', '')
        
        print(f"成功: ポート {port} (TCP) を開放しました。")
        return True
    except Exception as e:
        print(f"警告: UPnPによるポート開放に失敗しました。")
        print(f"詳細: {e}")
        print("手動でルーターのポート開放を行ってください。")
        return False

def create_new_server(client):
    # 1. サーバー設定の入力
    server_type = questionary.select(
        "サーバーの種類を選択してください:",
        choices=["VANILLA", "SPIGOT", "FORGE", "PAPER", "FABRIC"],
        default="VANILLA"
    ).ask()

    if not server_type:
        return

    version = questionary.text(
        "バージョンを入力してください (例: 1.20.4, latest):",
        default="latest"
    ).ask()

    port = questionary.text(
        "ホスト側のポート番号を入力してください:",
        default="25565",
        validate=lambda text: text.isdigit() and 1024 <= int(text) <= 65535 or "1024から65535の間の数字を入力してください"
    ).ask()

    memory = questionary.text(
        "割り当てるメモリ量 (例: 1G, 2G, 4G):",
        default="2G"
    ).ask()

    container_name = questionary.text(
        "コンテナ名を入力してください:",
        default="mc-server"
    ).ask()

    # EULAの確認
    agree_eula = questionary.confirm(
        "MinecraftのEULA (https://account.mojang.com/documents/minecraft_eula) に同意しますか？",
        default=False
    ).ask()

    if not agree_eula:
        print("EULAに同意しない場合、サーバーを起動できません。")
        return

    # データディレクトリの準備
    # minecraft_data フォルダの中にコンテナ名ごとのフォルダを作成して整理する
    base_data_dir = os.path.join(os.getcwd(), "minecraft_data")
    data_dir = os.path.join(base_data_dir, container_name)
    
    if not os.path.exists(data_dir):
        os.makedirs(data_dir)
        print(f"データディレクトリを作成しました: {data_dir}")
    else:
        print(f"既存のデータディレクトリを使用します: {data_dir}")

    # 環境変数の設定
    # itzg/minecraft-server イメージの仕様に基づく
    env = {
        "EULA": "TRUE",
        "TYPE": server_type,
        "VERSION": version,
        "MEMORY": memory
    }

    print("\n--- 設定内容 ---")
    print(f"種類: {server_type}")
    print(f"バージョン: {version}")
    print(f"ポート: {port}")
    print(f"メモリ: {memory}")
    print(f"コンテナ名: {container_name}")
    print(f"データ保存先: {data_dir}")
    print("----------------\n")

    confirm_start = questionary.confirm("この設定でサーバーを起動しますか？").ask()

    if not confirm_start:
        print("キャンセルしました。")
        return

    print("コンテナを起動しています... (初回はイメージのダウンロードに時間がかかります)")

    try:
        # 既存の同名コンテナがあるかチェック
        try:
            old_container = client.containers.get(container_name)
            print(f"警告: 同名のコンテナ '{container_name}' が既に存在します (Status: {old_container.status})。")
            overwrite = questionary.confirm("既存のコンテナを削除して作り直しますか？").ask()
            if overwrite:
                old_container.remove(force=True)
                print("既存のコンテナを削除しました。")
            else:
                print("処理を中断しました。")
                return
        except docker.errors.NotFound:
            pass # 存在しなければOK

        container = client.containers.run(
            "itzg/minecraft-server",
            detach=True,
            ports={'25565/tcp': int(port)},
            environment=env,
            name=container_name,
            volumes={data_dir: {'bind': '/data', 'mode': 'rw'}},
            restart_policy={"Name": "unless-stopped"}
        )
        
        print(f"\n成功！サーバーがバックグラウンドで起動しました。")
        print(f"コンテナID: {container.short_id}")
        print(f"ログを確認するには次のコマンドを実行してください: docker logs -f {container_name}")
        print(f"サーバーが完全に起動するまで数分かかる場合があります。")

        # UPnPの設定
        setup_upnp(port)
        print("注意: ローカルファイアウォール(macOS)が有効な場合、Dockerへの接続を許可する必要があります。")
        print("通常はDocker Desktopが自動的に処理しますが、接続できない場合はシステム設定を確認してください。")

    except Exception as e:
        print(f"\nエラーが発生しました: {e}")

def manage_existing_servers(client):
    while True:
        # Minecraftサーバーと思われるコンテナを取得
        # itzg/minecraft-server イメージを使用しているか、名前に mc-server が含まれるもの
        all_containers = client.containers.list(all=True)
        mc_containers = []
        for c in all_containers:
            is_mc = False
            # イメージタグの確認
            try:
                if c.image and c.image.tags:
                    for tag in c.image.tags:
                        if "itzg/minecraft-server" in tag:
                            is_mc = True
                            break
            except Exception:
                # イメージが見つからない場合などは無視
                pass

            # 名前の確認 (補助的)
            if "mc-server" in c.name:
                is_mc = True
            
            if is_mc:
                mc_containers.append(c)

        if not mc_containers:
            print("管理可能なMinecraftサーバーが見つかりませんでした。")
            return

        choices = []
        for c in mc_containers:
            status_icon = "🟢" if c.status == "running" else "🔴"
            choices.append(f"{status_icon} {c.name} (Status: {c.status}, ID: {c.short_id})")
        
        choices.append("戻る")

        selected_str = questionary.select(
            "管理するサーバーを選択してください:",
            choices=choices
        ).ask()

        if not selected_str or selected_str == "戻る":
            return

        # 選択されたコンテナを特定
        selected_id = selected_str.split("ID: ")[1].replace(")", "")
        container = client.containers.get(selected_id)

        # 操作メニュー
        action = questionary.select(
            f"サーバー '{container.name}' に対する操作:",
            choices=[
                "コマンド送信",
                "MOD/プラグイン追加",
                "ログを見る (リアルタイム)",
                "起動 (Start)",
                "停止 (Stop)",
                "再起動 (Restart)",
                "削除 (Remove)",
                "戻る"
            ]
        ).ask()

        if action == "コマンド送信":
            if container.status != "running":
                print("エラー: サーバーが起動していません。")
                continue
            
            while True:
                cmd = questionary.text("送信するコマンドを入力してください (空欄で戻る):").ask()
                if not cmd:
                    break
                
                print(f"コマンド '{cmd}' を送信中...")
                try:
                    # rcon-cli を使用してコマンドを送信
                    exit_code, output = container.exec_run(f"rcon-cli {cmd}")
                    print(f"--- 結果 ---\n{output.decode('utf-8')}\n------------")
                except Exception as e:
                    print(f"エラーが発生しました: {e}")

        elif action == "MOD/プラグイン追加":
            # サーバータイプの特定
            # コンテナの環境変数から TYPE を取得
            env_vars = container.attrs['Config']['Env']
            server_type = "VANILLA"
            for var in env_vars:
                if var.startswith("TYPE="):
                    server_type = var.split("=", 1)[1]
                    break
            
            target_folder = None
            if server_type in ["FORGE", "FABRIC"]:
                target_folder = "mods"
                file_type_name = "MODファイル (.jar)"
            elif server_type in ["SPIGOT", "PAPER", "BUKKIT"]:
                target_folder = "plugins"
                file_type_name = "プラグインファイル (.jar)"
            else:
                print(f"このサーバータイプ ({server_type}) はMODやプラグインの追加に対応していないか、自動判別できませんでした。")
                questionary.press_any_key_to_continue().ask()
                continue

            # データディレクトリの特定
            mounts = container.attrs.get('Mounts', [])
            host_data_dir = None
            for mount in mounts:
                if mount['Destination'] == '/data':
                    host_data_dir = mount['Source']
                    break
            
            if not host_data_dir:
                print("エラー: データディレクトリのマウントが見つかりませんでした。")
                continue

            dest_path = os.path.join(host_data_dir, target_folder)
            if not os.path.exists(dest_path):
                try:
                    os.makedirs(dest_path)
                    print(f"フォルダを作成しました: {dest_path}")
                except Exception as e:
                    print(f"フォルダ作成エラー: {e}")
                    continue

            print(f"追加先: {dest_path}")
            
            while True:
                file_path = questionary.path(f"追加する{file_type_name}のパスを入力してください (空欄で終了):").ask()
                
                if not file_path:
                    break
                
                if not os.path.exists(file_path):
                    print("ファイルが見つかりません。")
                    continue
                
                if not os.path.isfile(file_path):
                    print("ディレクトリは指定できません。ファイルを選択してください。")
                    continue

                try:
                    file_name = os.path.basename(file_path)
                    shutil.copy(file_path, os.path.join(dest_path, file_name))
                    print(f"追加しました: {file_name}")
                except Exception as e:
                    print(f"コピー中にエラーが発生しました: {e}")
            
            print("ファイルの追加が完了しました。反映するにはサーバーの再起動が必要です。")

        elif action == "ログを見る (リアルタイム)":
            print("ログを表示します。終了するには Ctrl+C を押してください。")
            try:
                subprocess.run(["docker", "logs", "-f", container.name])
            except KeyboardInterrupt:
                print("\nログ表示を終了しました。")
        
        elif action == "起動 (Start)":
            if container.status == "running":
                print("既に起動しています。")
            else:
                print("起動しています...")
                container.start()
                print("起動しました。")
        
        elif action == "停止 (Stop)":
            if container.status != "running":
                print("既に停止しています。")
            else:
                print("停止しています...")
                container.stop()
                print("停止しました。")
        
        elif action == "再起動 (Restart)":
            print("再起動しています...")
            container.restart()
            print("再起動しました。")
        
        elif action == "削除 (Remove)":
            confirm = questionary.confirm(f"本当にサーバー '{container.name}' を削除しますか？ (データは残ります)").ask()
            if confirm:
                print("削除しています...")
                container.remove(force=True)
                print("削除しました。")
                # コンテナがなくなったのでループの最初に戻ってリストを更新
                continue

def main():
    print("=== Minecraft Java Edition Server Manager (Docker) ===")

    # Dockerクライアントの確認
    try:
        client = docker.from_env()
        client.ping()
    except Exception as e:
        print("エラー: Dockerに接続できません。Dockerが起動しているか確認してください。")
        print(f"詳細: {e}")
        sys.exit(1)

    while True:
        mode = questionary.select(
            "メニューを選択してください:",
            choices=[
                "新規サーバー作成",
                "既存サーバー管理",
                "終了"
            ]
        ).ask()

        if mode == "新規サーバー作成":
            create_new_server(client)
        elif mode == "既存サーバー管理":
            manage_existing_servers(client)
        elif mode == "終了" or mode is None:
            print("終了します。")
            sys.exit(0)

if __name__ == "__main__":
    main()
