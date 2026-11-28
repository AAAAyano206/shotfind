# Changelog

## v0.1.0 — 2026-11-28

第一个版本。

- macOS Vision OCR（中/英/数字），可选依赖，未安装时自动退回文件名索引
- SQLite FTS5 trigram 全文索引，中文可搜；老版本 SQLite 退回 LIKE
- 增量扫描：路径 + 大小 + mtime 没变就跳过；`--force` 强制重认
- 时间过滤（`--since 7d`、`--before`、`--dir`）
- `scan` / `search` / `show` / `open` / `stats` / `prune` 命令
- 搜索结果带上下文片段；中文识别结果实测可用（截图里的「发票号码 01234567」能直接搜到）
