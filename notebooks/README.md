# Notebooks

探索性分析放这里，**不要**把结论只留在 notebook 里——一旦某个分析要进报告，
就把它固化成 `src/adlight/validation/` 或 `scripts/` 下的函数，并配测试。

## 建议命名

```
01-resilient-eda.ipynb          队列描述、缺失模式
02-cosinor-vs-ekf.ipynb         两种相位估计对照
03-missingness-sweep.ipynb      误差—缺失率曲线
04-thermal-anchor-dry-run.ipynb 皮温链路在合成数据上的预演
```

## 纪律

- 每个 notebook 顶部写：目的、输入数据、结论一句话
- 随机种子固定
- 不提交带输出的巨型 notebook（>1 MB 先清输出）
- 结论要能指向一个可运行的函数
