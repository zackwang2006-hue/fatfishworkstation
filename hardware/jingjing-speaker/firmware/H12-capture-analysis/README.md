# H12 离线捕获分析

显式读取 H11 RAW4/AFE 控制台捕获文件，复用原解析器，输出每通道整体及20ms窗口的幅度、RMS、DC与整数端点计数。只写分析JSON，不导出/播放录音，不连接串口或网络。

```powershell
node hardware/jingjing-speaker/firmware/H12-capture-analysis/analyze-capture.mjs --input saved-console.txt --out-dir analysis-new
```

输出父目录须存在，`analysis-new`必须是新目录。多段捕获必须加`--capture-index N`（从0计）；不拼接、不选择默认段。解析失败不创建目录；磁盘I/O失败的部分文件保留。测试仅使用合成PCM。

RAW4的槽0..3分别统计，不标左右麦/参考。AFE头只是设备及操作者声明。计数`positive_rail_count`/`negative_rail_count`分别是32767/-32768，提示端点占用，不能证明模拟电路削波。RMS包含DC；0幅度的dBFS为null，定义见结果字段。原始PCM和完整日志分别记录SHA。

窗口精确保留末尾不足320样本部分，不补零、不丢尾帧。日志没有采集时间戳/序号，因此只计算按16000Hz标称采样率推导的时长，**不能测量实际采样时钟、丢帧、网络时延或语音响应**。这些字段保持null。AEC抑制量、VAD准确率、功耗和温升也不从幅度统计推断。

台架记录使用`bench-record-empty.json`：真实槽序确认、参考播放条件、麦克风位置、仪器及固件/文件SHA齐备后再填实测值。现场保存录音、执行烧写/串口连接及联网服务均不由本工具自动进行。
