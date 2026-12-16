# -*- coding: utf-8 -*-
"""Starter marker sets.

These are deliberately small, canonical panels used to *probe* whether a
reference can represent a population. They are not intended as definitive
annotation signatures: the audit asks "does this reference contain anything
that distinguishes this population", not "is this the best marker list".

Supply your own with ``--markers markers.csv`` (columns: candidate,gene).
"""

MARKERS = {
    # --- cardiomyocyte / conduction -------------------------------------
    "Cardiomyocyte": ["TNNT2", "MYH7", "NPPA", "ACTC1", "TTN", "RYR2"],
    "Conduction": ["PRPH", "HCN4", "CNB1", "HEG1", "GJA5", "IRX3", "SHOX2",
                   "TBX3", "PITX2", "GJA1", "CNTN2", "SCN5A"],
    "Glial": ["S100B", "PLP1", "CALB1", "SOX10", "GFAP", "SLC1A3", "MPZ",
              "PLP2", "SOX9", "S100A1"],
    "Schwann/NeuralCrest": ["S100B", "PLP1", "MPZ", "SOX10", "COL1A1"],
    # --- stromal / vascular ---------------------------------------------
    "Fibroblast": ["DCN", "LUM", "COL1A2", "FBLN1", "PDGFRA"],
    "Fibroblast_activated": ["POSTN", "COL1A1", "COL3A1", "FN1", "TNC"],
    "SmoothMuscle": ["MYH11", "TAGLN", "ACTA2", "CNN1", "MYLK"],
    "Pericyte": ["RGS5", "PDGFRB", "NOTCH3", "KCNJ8", "ABCC9", "CSPG4"],
    "Endothelial_capillary": ["CA4", "RGCC", "BTNL9", "CD36", "AQP1"],
    "Endothelial_arterial": ["EFNB2", "SOX17", "GJA5", "HEY1"],
    "Mesothelial": ["MSLN", "WT1", "UPK3B", "KRT19", "KRT8"],
    # --- myeloid / lymphoid ---------------------------------------------
    "Macrophage": ["CD68", "CD163", "MRC1", "C1QA", "LYZ"],
    "Macrophage_SPP1hi": ["SPP1", "TREM2", "GPNMB", "FABP5", "APOE"],
    "Macrophage_LYVEhi": ["LYVE1", "FOLR2", "MRC1", "CD163"],
    "Monocyte": ["FCN1", "S100A8", "S100A9", "VCAN", "CD14"],
    "Neutrophil": ["FCGR3B", "CSF3R", "CXCR2", "S100A12", "FCN1"],
    "Mast": ["TPSAB1", "TPSB2", "CPA3", "MS4A2"],
    "T_cell": ["CD3D", "CD3E", "TRBC1", "IL7R", "CD2"],
    "B_cell": ["CD79A", "MS4A1", "CD19", "BANK1", "TCL1A"],
    "Plasma": ["JCHAIN", "MZB1", "DERL3", "XBP1"],
    "Lymphoid": ["PTPRC", "IL7R", "CD3D", "NKG7", "CD2"],
    # --- other -----------------------------------------------------------
    "Adipocyte": ["PLIN1", "ADIPOQ", "LPL", "CIDEC", "LEP"],
    "Neuronal": ["PRPH", "UCHL1", "STMN2", "SNAP25", "ELAVL4", "SYP"],
    "Epithelial": ["EPCAM", "KRT8", "KRT18", "KRT19"],
}


# Reference atlases abbreviate (CM, FB, EC, PC, MP, SMC, Adip, NC1_glial ...).
# Each candidate maps to a GROUP of reference rows matched by a regex
# (case-insensitive, searched anywhere in the row name). Extend with --alias.
ALIASES = {
    "Cardiomyocyte": [r"cm\d", r"^cm$", r"cardiomyocyte", r"acm", r"vcm"],
    "Conduction": [r"conduction", r"san_p", r"pacemaker", r"^avn"],
    "Glial": [r"glial", r"nc1", r"nc2"],
    "Schwann/NeuralCrest": [r"nc1", r"nc2", r"schwann", r"neural.?crest"],
    "Fibroblast": [r"fb\d", r"^fb$", r"fibroblast", r"^fib\b"],
    "Fibroblast_activated": [r"fb\d", r"^fb$", r"fibroblast", r"^fib\b"],
    "SmoothMuscle": [r"smc", r"smooth.?muscle"],
    "Pericyte": [r"pc\d", r"^pc$", r"pericyte", r"mural", r"^peri\b"],
    "Endothelial_capillary": [r"ec\d", r"^ec$", r"endothelial", r"^endo\b"],
    "Endothelial_arterial": [r"ec\d", r"^ec$", r"endothelial", r"^endo\b"],
    "Mesothelial": [r"meso"],
    "Macrophage": [r"mp($|[_+])", r"macro", r"myeloid", r"^mac\b"],
    "Macrophage_SPP1hi": [r"mp($|[_+])", r"macro", r"spp1", r"^mac\b"],
    "Macrophage_LYVEhi": [r"mp($|[_+])", r"macro", r"lyve1", r"^mac\b"],
    "Monocyte": [r"mono", r"myeloid"],
    "Neutrophil": [r"neutro", r"granulocyte"],
    "Mast": [r"mast"],
    "T_cell": [r"^t[_\d]", r"t[_ ]?cell", r"lymph", r"^t$"],
    "B_cell": [r"^b[_\d]", r"b[_ ]?cell", r"b_plasma"],
    "Plasma": [r"plasma"],
    "Lymphoid": [r"lymph"],
    "Adipocyte": [r"adip"],
    "Neuronal": [r"neuron", r"^nc1", r"neu_"],
    "Epithelial": [r"epi", r"epithelial"],
}
