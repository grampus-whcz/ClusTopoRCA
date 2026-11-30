# -*- coding: utf-8 -*-
"""修复算法浮动体：[!htb] + \\small，适用于 sn-article.tex 与 sn-article-zh.tex。"""
import io

for f in ["sn-article.tex", "sn-article-zh.tex"]:
    p = "/root/shared-nvme/work/agent/OpenRCA/tex/" + f
    s = io.open(p, encoding="utf-8").read()
    n1 = s.count("\\begin{algorithm}[t]")
    assert n1 == 1, (f, "begin", n1)
    s = s.replace("\\begin{algorithm}[t]", "\\begin{algorithm}[!htb]")
    old = "\\label{alg:pipeline}\n\\begin{algorithmic}[1]"
    n2 = s.count(old)
    assert n2 == 1, (f, "label", n2)
    s = s.replace(old, "\\label{alg:pipeline}\n\\small\n\\begin{algorithmic}[1]")
    io.open(p, "w", encoding="utf-8").write(s)
    print("fixed", f)
