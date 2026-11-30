#!/usr/bin/env python
"""Build the MDPI Electronics manuscript from sn-article.tex.

Creates  clusoporca_electronics.tex  + copies figures/bib into MDPI_template_ACS/.
"""
import io, os, shutil

TEXDIR = "/root/shared-nvme/work/agent/OpenRCA/tex"
MDPI = os.path.join(TEXDIR, "MDPI_template_ACS")
SRC = os.path.join(TEXDIR, "sn-article.tex")
DST = os.path.join(MDPI, "clusoporca_electronics.tex")

FIGS = ["0.framework.pdf", "0.bank_fault_anomaly_analysis.pdf",
        "0.graph.pdf", "0.hyperparameter.pdf"]

# ---------------------------------------------------------------- assets ----
for f in FIGS:
    shutil.copyfile(os.path.join(TEXDIR, f), os.path.join(MDPI, f))
shutil.copyfile(os.path.join(TEXDIR, "sn-bibliography.bib"),
                os.path.join(MDPI, "sn-bibliography.bib"))

# ------------------------------------------------------------ read + slice ----
text = io.open(SRC, encoding="utf-8").read()
i = text.index("\\section{Introduction}")
j = text.index("\\bigskip\n\n\\noindent \\textbf{Author Contributions}")
body = text[i:j].strip()

# ---------------------------------------------------------------- preamble ----
PREAMBLE = r"""% ClusTopoRCA manuscript for MDPI Electronics (generated 2026-11-22)
\PassOptionsToPackage{table}{xcolor}
\documentclass[electronics,article,submit,moreauthors]{Definitions/mdpi}

\firstpage{1}
\makeatletter
\setcounter{page}{\@firstpage}
\makeatother
\pubvolume{1}
\issuenum{1}
\articlenumber{0}
\pubyear{2026}
\copyrightyear{2026}
\datereceived{ }
\daterevised{ }
\dateaccepted{ }

%--------------- packages required by the manuscript body --------------------
\usepackage[most]{tcolorbox}
\usepackage{algorithm}
\usepackage{algpseudocode}
\usepackage{makecell}
\usepackage{threeparttable}
\usetikzlibrary{shapes.geometric, arrows.meta, positioning, calc}
\captionsetup[figure]{justification=justified, singlelinecheck=false}

%--------------- custom environments / commands (from the sn version) --------
\newtcolorbox{promptbox}[1][]{%
    title=Prompt Template,
    colframe=gray!50!black,
    colback=gray!10,
    fonttitle=\bfseries,
    boxsep=4pt,
    left=8pt, right=8pt,
    top=6pt, bottom=6pt,
    arc=2pt,
    fontupper=\small,
    boxrule=0.6pt,
    #1
}

\definecolor{mybgcolor}{HTML}{F4F4F4}

\tcbset{
    myshadowbox/.style={
        enhanced,
        skin=enhanced jigsaw,
        colback=mybgcolor,
        colframe=black,
        boxrule=0.5pt,
        arc=4pt,
        left=6pt, right=6pt, top=6pt, bottom=6pt,
        drop shadow=black!20
    }
}

\newcommand{\colorcell}[1]{
  \ifdim#1pt=0pt
    \cellcolor{orange!2}#1
  \else\ifdim#1pt<10pt
    \cellcolor{orange!10}#1
  \else\ifdim#1pt<20pt
    \cellcolor{orange!20}#1
  \else\ifdim#1pt<26pt
    \cellcolor{orange!26}#1
  \else\ifdim#1pt<29pt
    \cellcolor{orange!29}#1
  \else\ifdim#1pt<40pt
    \cellcolor{orange!40}#1
  \else\ifdim#1pt<50pt
    \cellcolor{orange!50}#1
  \else\ifdim#1pt<55pt
    \cellcolor{orange!55}#1
  \else\ifdim#1pt<60pt
    \cellcolor{orange!60}#1
  \else
    \cellcolor{orange!70}#1
  \fi\fi\fi\fi\fi\fi\fi\fi\fi
}

%--------------- title page ---------------------------------------------------
\Title{ClusTopoRCA: A Clustering-Enhanced Topological Framework with a Scoped Language Model for Microservice Root Cause Analysis}

\newcommand{\orcidauthorA}{0009-0008-3099-6204}
\newcommand{\orcidauthorB}{0000-0001-7498-3909}
\newcommand{\orcidauthorC}{0000-0003-1469-2063}
\newcommand{\orcidauthorD}{0000-0003-3243-1019}
\newcommand{\orcidauthorE}{0000-0001-5905-4677}
\newcommand{\orcidauthorF}{0000-0003-4504-6806}
\newcommand{\orcidauthorG}{0000-0003-4204-7424}

\Author{Dianlin Wang \textsuperscript{1,2,*}\orcidA{}, Tun Li \textsuperscript{1,2}\orcidB{}, Shangwen Wang \textsuperscript{1,2}\orcidC{}, Zhuo Zhang \textsuperscript{3}\orcidD{}, Bo Lin \textsuperscript{1,2}\orcidE{}, Yan Lei \textsuperscript{4}\orcidF{} and Xiaoguang Mao \textsuperscript{1,2}\orcidG{}}

\AuthorNames{Dianlin Wang, Tun Li, Shangwen Wang, Zhuo Zhang, Bo Lin, Yan Lei and Xiaoguang Mao}

\address{%
\textsuperscript{1} \quad College of Computer Science and Technology, National University of Defense Technology, Deya Road, Changsha 410073, Hunan, China\\
\textsuperscript{2} \quad Laboratory of Complex \& Critical Software Environment, National University of Defense Technology, Deya Road, Changsha 410073, Hunan, China\\
\textsuperscript{3} \quad Department of Special Technologies, Army Special Operations College, Chongxin Road, Guilin 541000, Guangxi, China\\
\textsuperscript{4} \quad School of Big Data \& Software Engineering, Chongqing University, Shazheng Street, Chongqing 400030, China}

\corres{Correspondence: wangdianlin@nudt.edu.cn}

"""

ABSTRACT = None
m = io.open(SRC, encoding="utf-8").read()
a = m.index("\\abstract{") + len("\\abstract{")
b = m.index("\n\n\\keywords", a)
abstract = m[a:b].strip()

KEYWORDS = "\\keyword{root cause analysis; microservice systems; temporal clustering; topological analysis; causal consistency; large language models}"

DECLS = r"""
\authorcontributions{Dianlin Wang: methodology, data curation, writing and experiments; Tun Li: review; Shangwen Wang: review; Zhuo Zhang: review and editing; Bo Lin: review; Yan Lei: review; Xiaoguang Mao: review.}

\funding{This research received no external funding.}

\institutionalreview{Not applicable.}
\informedconsent{Not applicable.}

\dataavailability{The data and code supporting the findings of the study are openly available in the GitHub repository at \url{https://github.com/grampus-whcz/ClusTopoRCA}.}

\conflictsofinterest{The authors declare no conflicts of interest.}

"""

OUT = (PREAMBLE
       + "\\abstract{" + abstract + "\n\n"
       + KEYWORDS + "\n\n"
       + "\\begin{document}\n\n"
       + "\\setcounter{section}{0}\n\n"
       + body + "\n\n"
       + "\\reftitle{References}\n\n"
       + "\\bibliography{sn-bibliography}\n\n"
       + "\\end{document}\n")

io.open(DST, "w", encoding="utf-8", newline="\n").write(OUT)
print("written:", DST, len(OUT), "chars")
