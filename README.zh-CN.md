# 演出前检查 · Mixxx

为 [Mixxx #15558](https://github.com/mixxxdj/mixxx/issues/15558) 提供的独立 Windows 工具。它不会拦截 Mixxx 自带的导出按钮。请从本工具执行导出。

## 使用

1. 在 Mixxx 中保存歌单或曲箱并退出，让最近的修改写入数据库。双击解压后的 MixxxPreflight.exe（源码构建版在 dist 目录），无需安装。只打开自己信任的曲库，数据库里的路径决定要复制哪些文件。
2. 选取 mixxxdb.sqlite（Windows 通常位于 %LOCALAPPDATA%\Mixxx）。从列表选歌单或曲箱，点「开始检查」。选中行后，底部可查看和复制完整路径及说明。
3. 「有差异」表示文件标签缺失或位置明显不一致。「待核对」表示只能部分判断，例如调性写法不同、BPM 存在舍入、格式不支持或热提示点有轻微偏移。「不可导出」会阻止整批导出，先修复缺失文件或调整歌单。「已匹配」仅代表列出的可核对字段一致。
4. 有疑问时取消导出，回到 Mixxx 备份并按需要手动同步元数据，退出后重新检查。工具不会主动写标签。确认继续会把音频按原样复制到选定目录下新建的 Mixxx-日期-时间 文件夹，并写入相对路径的 playlist.m3u8。歌单按原顺序保留重复项，曲箱按路径排序。若复制时断开 U 盘或空间不足，未完成文件保留 .part 后缀，已完成的曲目可能留在目标文件夹中，请核实后另行导出。

## 核对范围

- 参照 Mixxx 2.5 的 schema.xml、CueDAO 及 Serato Markers2 实现。只读 SQLite，读取本地音频标签，不联网。仅选择文件不会自动同步。
- MP3、AIFF 读取 ID3 的 GEOB:Serato Markers2、TKEY、TBPM。FLAC、Ogg Vorbis 读取 SERATO_MARKERS_V2 或 SERATO_MARKERS2、INITIALKEY/KEY、BPM/TEMPO。WAV、M4A 等部分其他音频仅能警告后复制。
- 热提示点 1–8 比较编号和位置。Mixxx 双通道引擎采样位置除以两倍采样率得到秒。误差不超过 1 ms 视为匹配，1–65 ms 提示复核解码偏移，超过 65 ms 提示差异。BPM 允许 0.01 的误差。调性按文本比较，不转换调号。
- 不比较旧版 Markers_、提示点颜色与名称、主提示点、循环、节拍网格或实际播放器兼容性。BPM 匹配不能证明网格已同步。演出前请在目标设备上试播。

## 开发与复测

Python 3.11，源码入口 app.py，随附 Mutagen 1.47.0 wheel，许可见 COPYING。用已具备 PyInstaller 的 Python 运行 build.py 生成 Windows 单文件版。测试需 FFmpeg 和 Mixxx 2.5 源码中的 res/schema.xml，运行 python -X utf8 test.py "schema.xml 的路径"。测试创建独立临时数据库和静音文件，不需要个人音乐库。未在实际安装的 Mixxx 或 Serato 硬件上验证。

本项目按 GPL-2.0-or-later 开源。运行 python test_edges.py 复测边界条件。使用 pywin32 可给 test.py 增加第二个参数 dist/MixxxPreflight.exe 来复测正式窗口。
