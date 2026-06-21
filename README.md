# 剪贴板工具
Windows 平台剪贴板历史记录管理工具，方便查看、复用过往复制内容。

## 一、直接使用
前往仓库右侧 Releases 下载打包好的 exe 程序，双击即可运行，无需安装 Python 环境。

## 二、源码运行（二次开发）
1. 安装 Python 环境
2. 克隆/下载本仓库源码
3. 运行命令：
python 剪贴板工具.py

三、自行打包 EXE
使用 PyInstaller 一键打包为 Windows 可执行程序，命令如下：
运行
pyinstaller -F 剪贴板工具.py

四、开源贡献
欢迎 Fork 仓库修改代码，修复 bug、新增功能都可以提交 Pull Request（PR），我会定期审核合并更新。