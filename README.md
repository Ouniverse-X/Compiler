# SysY 编译器学习笔记与练习

北航编译技术课程的个人学习记录。练习以 Java 17 编译器为基础，从词法和递归下降分析，逐步扩展到语义检查、三地址 IR 和 MIPS 代码生成。

## 期末上机

- [八页备考手册](FinalPrep/guide.pdf) · [LaTeX 源文件](FinalPrep/guide.tex)　包含修改位置、两套专项练习、排错和实现问答。
- [两小时综合模拟卷](FinalPrep/mock.pdf) · [LaTeX 源文件](FinalPrep/mock.tex)　练习后测循环、右结合运算、求值顺序和错误恢复。
- [测试用例](FinalPrep/cases.json) · [自测脚本](FinalPrep/verify.py)　覆盖 4 个基线、12 个专项和 17 个综合用例。

在仓库根目录运行。将路径换成自己的编译器目录或 ZIP，另行准备课程版 MARS。脚本要求入口 Compiler.java 位于顶层，支持 compiler.emitComparison，并按约定生成优化前后两份 MIPS。

```bash
SRC=/path/to/compiler
MARS=/path/to/mars-2026-BUAA.jar
python3 FinalPrep/verify.py "$SRC" --mars "$MARS" --suite baseline
python3 FinalPrep/verify.py "$SRC" --mars "$MARS" --suite mock --keep
```

专项练习分别使用 `--suite a` 和 `--suite b`。单点调试可用 `--case mock-order --keep`。先核对错误行号和运行输出，再比较周期。

## 期中上机

[考场速查](ExamPrep/01_考场速查.md) · [第一轮八题](ExamPrep/04_新题题面.md) · [第二轮六题](ExamPrep/05_第二轮新题题面.md) · [基线样例](ExamPrep/06_baseline自测样例.md)

[21 组共 626 个用例](Midterm/tests/COVERAGE.md) 覆盖词法边界、语法树结构、错误恢复及长表达式。各题独立练习。测试探针依赖本项目的 frontend 接口，其他实现可直接取用 [输入和期望输出](Midterm/tests/cases/)。

```bash
python3 Midterm/tests/run.py --list
python3 Midterm/tests/run.py baseline --source /path/to/parser
python3 Midterm/tests/run.py for --source /path/to/practice
```

## 优化笔记

[少了一条乘法，程序怎么还变慢了？](DesignDocs/optimization_article.md) 从循环强度削弱讲到寄存器压力、数组别名和汇编级优化。

练习和笔记包含 AI 辅助整理的内容。课程原件、第三方项目、仿真器、提交压缩包及个人运行记录不随仓库发布。
