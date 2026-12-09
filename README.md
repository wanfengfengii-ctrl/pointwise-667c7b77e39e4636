# 接缝超声复测库

采集仪向待核组或正式组写入整点原样。质检员可先开读点，再办理一笔区间移交，对照新旧读点。整理按点号收拢盘上的载荷。卷每次由一个库实例打开，该实例支持采集、办理移交、整理和读点的线程交错。

```python
from struct import pack
from jointscan import Store

with Store('night-shift') as volume:
    volume.put('pending', 10, pack('<hh', 2, 6))
    with volume.snapshot('pending', 10, 13) as before:
        receipt = volume.move(10, 13)
        for row in before:
            print(row.point, row.raw.hex(), row.peak)
    with volume.snapshot('formal', 10, 13) as after:
        for row in after:
            print(receipt, row.point, row.raw.hex(), row.peak)
    volume.compact()
```

组名为 `pending` 和 `formal`。点号从 0 到 4294967295。区间左闭右开，右端可以取 4294967296。`put` 接收最多 1 MiB 的非空小端有符号 16 位原样，原字节长度须为偶数。同组同点采录替换该点原样。`put` 和 `move` 成功时返回递增的整数确认号，空移交也可确认。非法组、点号、区间或样本受控报 `ValueError`。`snapshot` 省略区间时读整组，逐条返回 `Reading(point, raw, peak)`。使用上下文或 `close()` 关闭读点，再关闭库。

`Store` 接收目录路径。归档功能引入前的完整 V1 卷只含采录与整理。`tests/v1.fixture.json` 保存了一个可以直接复原的短卷。`payload_bytes()` 和 `payload_peak()` 返回载荷逻辑长度及本次开库期间峰值，单位为字节。运行约定计入暂存及已删未关闭的载荷，日志与目录记录属于元数据。`BadVolume` 表示无法读取的卷元数据或载荷。

## 班次对照

待核点 10 原样循环 `[2,6]`，正式组同号原样为 `[8,9]`。正式点 11 只有正式组有值。开旧点后开始整理，实际有载荷已写入且整理暂停时完成 `[10,21)` 移交，再补采待核点 10 为 `[30,31]`。正式点 10 应交 `[2,6]`，待核点 10 应交 `[30,31]`，正式点 11 保持 `[7,7]`。放行整理后仍应得到同样的当前归属。旧点交开点时原样。

根目录运行 `python3 -B incident.py --case move-refill` 核对在线班次。`--case crash-cuts` 分别在移交短写、移交完整失答和移交后整理发布短写处强停子进程，并从同一目录重开。`PAUSE`、`PACK` 和 `REOPEN` 报实收点号及点 10 的首对样值、载荷摘要和峰峰值。核验逐字节比较全部点，`CUT` 报实际写入长度、记录全长和子进程退出码。盘额班次每点使用 1 MiB 原样。

根目录的 `.pointwise-runtime.json` 是运行约定，含 `version`、`kind`、`setup`、`verify` 和 `demo`。`verify` 核运行、原样和强停续办，失败退出非零。`demo` 走在线暂停和整理发布短写两段，展示好坏实况，夹具错误才中止。`python3 -B -m unittest discover -s tests` 运行原回归。
