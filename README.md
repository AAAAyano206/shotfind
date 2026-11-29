# shotfind 🔍


[![test](https://github.com/AAAAyano206/shotfind/actions/workflows/test.yml/badge.svg)](https://github.com/AAAAyano206/shotfind/actions/workflows/test.yml)
[![release](https://github.com/AAAAyano206/shotfind/actions/workflows/release.yml/badge.svg)](https://github.com/AAAAyano206/shotfind/actions/workflows/release.yml)
截了图，过两天想找里面那句话——只记得「发票」或者「KeyError」？shotfind 用 macOS 自带的 Vision 框架把截图里的文字认出来，存进一个能搜的本地索引。

```
$ shotfind search 发票
   2  2026-11-28 22:51  invoice.png
      星巴克咖啡 消费小票 发票号码 01234567 拿铁大杯 28.00 元 2026-11-28

$ shotfind search KeyError --since 7d
   1  2026-11-28 22:51  error.png
      …Traceback (most recent call last): KeyError: 'clipnest' 在 index.py 第 42 行
```

## 特点

- **本地 OCR**：调用 macOS 的 Vision（`VNRecognizeTextRequest`），中文、英文、数字都能认，**不联网、不上传**。
- **中文可搜**：SQLite FTS5 的 `trigram` 分词，搜「发票」「拿铁」都能命中；老 SQLite 自动退回 `LIKE`。
- **增量索引**：按「路径 + 大小 + mtime」判断是否变化，第二次扫描几乎瞬间完成；`--force` 才重新识别。
- **组合查询**：`--since 7d` / `--since 2026-11-01` / `--before` / `--dir` 一起用。
- **没装 OCR 也能用**：只索引文件名；装 OCR 额外依赖后自动开始认字。
- 纯标准库（OCR 部分是可选的 `pyobjc-framework-Vision`）。

## 用法

```bash
shotfind scan ~/Pictures --since 7d   # 建/更新索引
shotfind search 发票 --since 30d      # 按内容找截图
shotfind stats                        # 索引状态
```

## 安装

```bash
pipx install "shotfind[ocr] @ git+https://github.com/AAAAyano206/shotfind"
```

只想按文件名搜（不装 pyobjc）：

```bash
pipx install git+https://github.com/AAAAyano206/shotfind
```

`shotfind stats` 里会显示 OCR 是否可用。

## 快速开始

```bash
shotfind scan                      # 扫 Desktop / Downloads / Pictures / Pictures/Screenshots
shotfind scan ~/Desktop --since 7d # 只扫最近一周改过的
shotfind search 发票                # 搜文字
shotfind search 拿铁 --since 2026-11-01 --dir Desktop
shotfind show 2                    # 看这张的完整识别文本
shotfind open 2                    # 在预览里打开
shotfind stats                     # 索引了多少张、多少字
shotfind prune                     # 清掉文件已经删掉的记录
```

`scan` 支持的扩展名：png / jpg / jpeg / heic / webp / tiff / bmp / gif，单张默认上限 20 MB（`--max-size` 可调），会跳过隐藏目录。

## 定时扫描（launchd）

`~/Library/LaunchAgents/dev.shotfind.scan.plist`：

```xml
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
  <key>Label</key><string>dev.shotfind.scan</string>
  <key>ProgramArguments</key>
  <array>
    <string>/Users/你/.local/bin/shotfind</string>
    <string>scan</string>
  </array>
  <key>StartInterval</key><integer>3600</integer>
  <key>RunAtLoad</key><true/>
</dict>
</plist>
```

```bash
launchctl load ~/Library/LaunchAgents/dev.shotfind.scan.plist
```

每小时扫一次，增量索引基本不占 CPU。

## 数据放在哪

- 索引：`~/.shotfind/index.db`（SQLite，FTS5 索引在同一个文件里）
- 截图本身不动：只在索引里记路径，不复制、不修改、不上传。

## 开发

```
shotfind/
├── ocr.py      # Vision 封装（不可用时返回 None）
├── scan.py     # 遍历目录 + 增量判断
├── index.py    # SQLite + FTS5 + 时间/路径过滤
├── snippet.py  # 搜索结果上下文
└── cli.py      # 命令行
```

```bash
uv venv && uv pip install -e ".[dev,ocr]"
pytest        # 13 个测试
```

## 发版

```bash
git push origin main
git tag -a v0.2.0 -m "v0.2.0" && git push origin v0.2.0
```

## License

MIT
