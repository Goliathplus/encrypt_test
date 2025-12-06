import hashlib
import os
import sys
import time
import getpass
import subprocess

# ---------------------------------------------------------
# 進階設定：不寫死 Secret，而是動態讀取
# ---------------------------------------------------------

class Colors:
    BLUE = '\033[94m'
    GREEN = '\033[92m'
    WARNING = '\033[93m'
    FAIL = '\033[91m'
    ENDC = '\033[0m'
    BOLD = '\033[1m'

def get_app_secret():
    """
    依序嘗試讀取 APP SECRET (Pepper):
    1. 環境變數 'STEALTH_SECRET'
    2. 本地檔案 'stealth.key'
    3. 手動輸入 (最不建議，因為容易打錯)
    """
    # 1. Check Environment Variable
    env_secret = os.getenv("STEALTH_SECRET")
    if env_secret:
        print(f"{Colors.GREEN}[*] Loaded Secret from Environment Variable.{Colors.ENDC}")
        return env_secret

    # 2. Check Local File (Ignored by Git)
    key_file = "stealth.key"
    if os.path.exists(key_file):
        try:
            with open(key_file, "r") as f:
                file_secret = f.read().strip()
            if file_secret:
                print(f"{Colors.GREEN}[*] Loaded Secret from local file '{key_file}'.{Colors.ENDC}")
                return file_secret
        except Exception:
            pass

    # 3. Fallback to User Input
    print(f"{Colors.WARNING}[!] No secret found in ENV or stealth.key{Colors.ENDC}")
    print(f"{Colors.WARNING}[!] You must enter the App Secret manually.{Colors.ENDC}")
    manual_secret = getpass.getpass(f"{Colors.BLUE}Enter App Secret (Pepper): {Colors.ENDC}")
    
    if not manual_secret:
        print(f"{Colors.FAIL}[!] Critical: Secret cannot be empty. Exiting.{Colors.ENDC}")
        sys.exit(1)
        
    return manual_secret

def get_input(prompt, default=None):
    if default:
        user_input = input(f"{prompt} [{default}]: ")
        return user_input if user_input.strip() else default
    else:
        return input(prompt)

def derive_dynamic_salt(app_secret, wallet_addr, version):
    # Salt = SHA256( Secret_Pepper + Wallet + Version )
    raw_str = f"{app_secret}_{wallet_addr}_{version}"
    return hashlib.sha256(raw_str.encode('utf-8')).digest()[:16]

def derive_keys(password, salt_bytes, iterations):
    print(f"\n{Colors.WARNING}[*] Deriving Keys... (Iterations: {iterations:,}){Colors.ENDC}")
    start_time = time.time()
    dk = hashlib.pbkdf2_hmac('sha256', password.encode('utf-8'), salt_bytes, iterations, 48)
    print(f"{Colors.GREEN}[+] Key Generated in {time.time() - start_time:.2f}s{Colors.ENDC}")
    return dk[:32].hex(), dk[32:].hex()

def process_file(mode, app_secret):
    if mode == 'encrypt':
        target_file = get_input("Input Filename", "secret.txt")
        if not os.path.exists(target_file): return
    else:
        target_file = get_input("Input Hex File", "payload.hex")
        if not os.path.exists(target_file): return

    wallet = get_input("Wallet Address", "0x123456789")
    version = get_input("Version Number", "1")
    password = getpass.getpass(f"{Colors.BLUE}Passphrase: {Colors.ENDC}")
    iters = int(get_input("Iterations", "200000"))

    salt_bytes = derive_dynamic_salt(app_secret, wallet, version)
    key, iv = derive_keys(password, salt_bytes, iters)

    if mode == 'encrypt':
        temp_bin = "temp.bin"
        out_hex = target_file + f"_v{version}.hex"
        cmd = ["openssl", "enc", "-aes-256-ctr", "-K", key, "-iv", iv, "-nosalt", "-in", target_file, "-out", temp_bin]
        subprocess.run(cmd, check=True)
        with open(temp_bin, 'rb') as f:
            hex_data = f.read().hex()
        with open(out_hex, 'w') as f:
            f.write(hex_data)
        os.remove(temp_bin)
        print(f"\n{Colors.GREEN}[SUCCESS] Encrypted Payload: {out_hex}{Colors.ENDC}")

    else:
        temp_bin = "temp_restore.bin"
        out_file = "restored_" + target_file.replace(".hex", "") + ".txt"
        try:
            with open(target_file, 'r') as f:
                bin_data = bytes.fromhex(f.read().strip())
            with open(temp_bin, 'wb') as f:
                f.write(bin_data)
            cmd = ["openssl", "enc", "-d", "-aes-256-ctr", "-K", key, "-iv", iv, "-nosalt", "-in", temp_bin, "-out", out_file]
            subprocess.run(cmd, check=True)
            print(f"\n{Colors.GREEN}[SUCCESS] Decrypted: {out_file}{Colors.ENDC}")
        except Exception as e:
            print(f"{Colors.FAIL}Error: {e}{Colors.ENDC}")
        finally:
            if os.path.exists(temp_bin): os.remove(temp_bin)

def main():
    print("=== Stealth Encryptor (Secure Secret) ===")
    
    # 程式啟動時，先獲取 Secret
    APP_SECRET = get_app_secret()
    
    print("\n1. Encrypt")
    print("2. Decrypt")
    c = input("Choice: ")
    if c == '1': process_file('encrypt', APP_SECRET)
    elif c == '2': process_file('decrypt', APP_SECRET)

if __name__ == "__main__":
    main()