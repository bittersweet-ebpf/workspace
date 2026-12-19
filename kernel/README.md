在 TencentOS Server 4 (TK4) 上编译内核及同版本 `bpftool`：

```bash
wget https://cdn.kernel.org/pub/linux/kernel/v7.x/linux-7.3.8.tar.xz
tar -xvf linux-7.3.8.tar.xz
sudo ./setup.sh
./compile.sh linux-7.3.8
cd linux-7.3.8
sudo make modules_install
sudo make install
```

`compile.sh` 会自动清空签名证书路径、关闭模块签名与 lockdown、开启 BTF（使用 TK4 自带的 `dwarves >= 1.25`），并编译匹配的 `tools/bpf/bpftool/bpftool`。
