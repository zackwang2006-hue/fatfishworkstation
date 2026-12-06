# H11 本地捕获转 WAV

这是离线文件工具。它读取已经保存的控制台文本，不枚举/打开串口、不访问网络、不创建后端任务。显式调用导出会在指定的新目录写入 WAV 和来源记录；不会覆盖已有目录。这里只使用合成样本测试，没有读取用户录音或实机采音。

在仓库根目录运行（先准备输出父目录）：

```powershell
node hardware/jingjing-speaker/firmware/H11-audio-host/capture-wav.mjs --input saved-console.txt --out-dir exports/new-capture
```

RAW4 默认只导出四通道 `diagnostic.wav`。明确指定 `--raw-slot 0`、`1`、`2` 或 `3` 才另生成 `mono.wav`；数字表示 DMA 槽索引，不能据此宣称已识别左右麦或参考信号。工具不求平均、不擅自丢弃参考通道、不做 AEC。若日志有多个完整捕获，需要显式 `--capture-index N`，从0开始；不会自动拼接。

AFE 头声明单声道时，工具直接导出该单声道，不再选 raw slot。`operator_attested` 只代表操作者的声明，日志文本既不证明槽序实测，也不证明 AFE 音质或身份认证。

## 接受的帧界定

```text
RAW4_PCM16LE_HEX frames=1600 rate=16000 order=candidate_1_3_2_4 NO_AEC
<每行偶数个十六进制字符>
RAW_END
```

```text
AFE_PCM16LE_HEX samples=16000 rate=16000 channels=1 mapping=operator_attested slots=0,2,1 NO_NETWORK
<每行偶数个十六进制字符>
AFE_END
```

允许 CRLF/LF/CR 换行以及块外普通日志；块内出现日志、非十六进制、错误终止符、嵌套捕获、长度不足/超出或 `RAW_ABORT_PRIVACY` / `AFE_ABORT_PRIVACY` 均拒绝。声明的采样数必须与真实字节数一致，不补零、不静默截短。上限20 MiB日志、32个捕获、每捕获60秒、每个十六进制行4096字符。后端要求的100ms最短时间由真实校验器检查；较短诊断样本可导出，但记录为不满足上传格式。

`capture-metadata.json` 记录整个输入文件 SHA、捕获索引、采样数、选槽/AFE声明、每个输出 SHA 和后端格式校验结果。`eligible_format:true` 只表示满足现有规范44字节头/16kHz/单声道/PCM16LE的文件约束，不代表允许上传或包含可识别语音。原始诊断 WAV 有四通道，不能直接交给当前单声道后端。

文件写入前完成解析和验证。若发生磁盘I/O失败，已经创建的部分输出保留为失败证据，工具不自动删除；应换新目录重试。导出的音频是调用者明确保存的本地文件，不声明安全擦除磁盘或操作系统副本。

测试入口：

```powershell
python hardware/jingjing-speaker/verification/h11/audio/run_checks.py
```

实际调用 Node 测试，另存带时间戳的 TAP、输入SHA和JSON结果；保留合成导出文件。板上 AFE、网络网关和真实语音性能不由这些主机测试代签。
