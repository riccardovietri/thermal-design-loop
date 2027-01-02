# Literature survey

## Second pass (2026-11-11, full-text sources)
Read in full text unless marked.

- **OCP OAI System Liquid Cooling Guidelines** (Meta, Microsoft, Intel, CoolerMaster, Wiwynn, Boyd and others, March 2023):
  1.5 LPM/kW as the typical target (10 K rise), range 1.25–2.0 LPM/kW; under 0.02 °C/W case-to-inlet with interface material for
  a 1 kW module on a 30 × 30 mm heater, PG25, 2–5 LPM, "ideal conditions"; test-vehicle lid recommended below 75 °C; cold-plate
  structures "could be straight fin, pin fin, and offset fin", internal features 0.1–1.0 mm.
  https://www.opencompute.org/documents/oai-system-liquid-cooling-guidelines-in-ocp-template-mar-3-2023-update-pdf
- **Ortega, Caceres, Uras, Kisitu, Chowdhury, Radmard, Heydari**, "Determination of the Thermal Performance Limits for Single Phase
  Liquid Cooling Using an Improved Effectiveness-NTU Cold Plate Model", ASME InterPACK2022-97421: skived copper plate, fin 0.2 mm,
  channel 0.2 mm, height 4 mm, length 43 mm, PG25 at 32 °C inlet, 1 kW; minimum measured 0.012 °C/W at 2.6 LPM (base to inlet);
  6.3 psi at 2.6 LPM for the whole plate; fully laminar (Re < 200). Plate width and base thickness are not given in the text.
  https://par.nsf.gov/servlets/purl/10435523
- **Ramakrishnan et al.** (SUNY Binghamton), cold plates for multi-chip server modules: 6.2–6.7 kPa at 1 LPM, DI water, whole plate
  including manifolds. https://par.nsf.gov/servlets/purl/10058150
- **CoolIT 4 kW plate** (vendor page): under 0.009 °C/W at 1.5 LPM per kW; 8 psi across the full loop including fittings and
  quick-disconnects; inlet temperature and footprint not stated.
- **OCP ACS Cold Plate Requirements** and **Cold Plate Cooling Loop Requirements Rev 2**: list what to publish (pressure-flow and
  resistance-flow curves); no numeric pressure-drop or resistance limit.
- No public case-temperature limit was found for H100 SXM, B200 or MI300-class parts. Package powers found: H100 SXM up to 700 W
  (vendor page), HGX B200 1000 W (Lenovo product guide), MI300X 750 W and MI355X 1400 W (AMD datasheets).
- **Offset strip fins:** the Manglik & Bergles (1995) correlations (constants confirmed from two secondary full texts; original not
  read) are fitted mostly to air data at moderate to high Reynolds number; Vangeffelen, Buckinx, Vetrano, Baelmans (KU Leuven,
  arXiv:2107.10719 and arXiv:2204.09605) report that in steady laminar micro-channels they under-predict friction by 20% on average
  and Nusselt number by 70% on average, and give replacement correlations of the form f = c0/Re + c1 and Nu = d0 + d1·Re (reference
  length is the strip length; read their definitions before use).
- **Wavy channels:** Kundu (2001, MS thesis, University of Cincinnati, supervisor Manglik), 2D and 3D sinusoidal corrugated ducts at
  Pr = 1: in 2D, friction and Nusselt number stay essentially flat at Re 50–100 and rise only from about Re 200; 3D adds
  longitudinal vortices from the side walls. Ghorbani et al. (Scientific Reports 12:5882, 2022), 3D conjugate simulations at
  Re 300–900: Nusselt number up to 3.95× and friction 3.15× straight at Re 500.
- No source was found comparing these planforms with straight fins at equal pumping power or equal pressure drop at Re 100–200.
- **Manufacturing:** Boyd fabrication guide: copper skived fins 0.1–0.8 mm thick, 0.1 mm minimum gap. No source gives a volume
  process or feature limit for offset-strip, wavy or pin-fin copper at 0.1–0.3 mm.
- Not found: a source for 0.03 K/W as a power-electronics cold-plate minimum (nearest: under 0.04 °C/W for data-centre liquid
  cooling, Amkor IMAPS slides 2021).

## First pass (2026-11-10, automated web survey)

Produced by an automated web survey (about 20 searches, 20 page fetches). **Confidence is uneven.** Many PDFs could not be opened
(OCP specifications, the Stanford and Kong manifold papers, the Boyd guide), so entries marked *snippet* come from search-result
excerpts and have not been checked against the full text. Do not cite a *snippet* number externally without reading the source.

### What it means for this project
- **Pressure budget.** No OCP or ASHRAE document that could be read gives a per-cold-plate limit. The only per-plate figure is a
  vendor listing: under 20 kPa at about 1.8 L/min for a GB200-class plate. The 6 kPa budget therefore remains an allocation. (superseded by second pass)
- **Equal-pressure comparisons are missing from the literature found.** No study gave numbers for any topology against straight
  microchannels at equal pressure drop or pumping power. This study's Pareto comparison addresses that directly.
- **Jets vs microchannels depends on size.** Lee & Vafai (1999): microchannels preferred below about 70 × 70 mm, jets comparable
  or better above (abstract only). Robinson (2009): jets run at lower pressure and higher flow, microchannels the reverse.
  Both agree with the slot-jet sweep here.
- **Manifold microchannels** are the best-documented high-performance option, but on heaters of about 1 cm² or less (*snippet*).
- **Reduced-order models for manifold microchannels exist**, which supports modelling them in 2D here (table below).

### Topologies
| Topology | Reported result | Pressure / flow | Basis | Source |
|---|---|---|---|---|
| Manifold microchannel, CFD design, water | 700 W/cm² at 0.023 K/W | 22 kPa, 1.3 L/min | Simulated, *snippet* | Kong et al., J. Electron. Packag. 2025 |
| Manifold microchannel, copper inverse-opal | 0.068 cm²·K/W convective, above 1 kW/cm² | 32 kPa total | Measured, *snippet* | Kong et al. 2024 |
| Manifold microchannel | 15.5 W/K per cm² | 0.005 W pumping power | Measured, as cited in a review | Copeland 2005 (citing Muller/Frechette) |
| Jet array vs microchannel | Both remove 250 W/cm² at 85 °C under 0.1 W pumping | Jets: lower ΔP, higher flow | Model, abstract | Robinson, IEEE Trans. CPMT 2009 |
| Jet interlayer, 1 cm² | 180 W/cm² at 100 µm pitch | 1 bar, 300 mL/min | Simulated, *snippet* | Brunschwiler et al. 2009 |
| Microchannel + pin-fin hybrid | 0.208 K·cm²/W | about 10 kPa | *snippet*, source not confirmed | — |
| Wavy channels | Nu +32% vs straight at 4 m/s | Penalty smaller than gain (qualitative) | Simulated, *snippet* | — |
| Gyroid lattice | About 2.4× lower resistance than pin fins | ΔP +63% for 10 → 6 mm cells | Mixed, *snippet* | — |

### Manufacturing limits
| Process | Limit reported | Source |
|---|---|---|
| Skiving, copper | Fin 0.1–0.8 mm, minimum gap 0.1 mm | Boyd fabrication guide (*snippet*) (superseded by second pass) |
| Skiving, other vendors | Fin 0.15–1.0 mm, pitch 0.4–3.5 mm; aspect ratio 12–15 | Vendor catalogues, a patent; values disagree |
| CNC milling | Channel and fin 0.5 mm | Copeland 2005 |
| Copper mini-channel optimum | Fin and gap 100–200 µm, height 1–2 mm | Ortega & Caceres, ASME 2022 (*snippet*) (superseded by second pass) |
| Etching + diffusion bonding, laser cutting, additive | Not found | — |

### System-level requirements
- ASHRAE liquid-cooling classes W17, W27, W32, W40, W45, W+; a 40 °C supply sits in W40 (vendor summary, not ASHRAE's text).
- OCP Cold Plate Test Specification V1.0.0 defines pressure-drop and flow test methods, apparently not limits (*snippet*). (superseded by second pass)
- NVIDIA GB200 NVL72, secondary sources that conflict: inlet 18–32 °C, 20–25 °C or up to 45 °C; rack flow 80 to 130 L/min; 1.5 bar system pressure.
- Not found: a primary-source flow-per-kW figure; case or junction temperature limits (not searched). (superseded by second pass)

### Reduced-order models
| Model | Agreement | Checked against | Source |
|---|---|---|---|
| Manifold microchannel correlations, fit to 490 CFD cases | Friction within 0.7%; Nu mean 0.4%, worst 11–12% | CFD only | Yuruker, Mandel, Shooshtari, Ohadi, ITherm 2019 / Electronics Cooling 2022 |
| Porous-zone manifold model | Pressure drop within 5% | Experiment; thermal side not validated (*snippet*) | 2024 conference paper |
| Porous-medium microchannel layer | Not retrieved | 3D single-channel CFD (*snippet*) | Nonino & Savino 2025 |

### Sources read in full or in part
- Copeland, "Review of Low Profile Cold Plate Technology for High Density Servers", Electronics Cooling, 2005: https://www.electronics-cooling.com/2005/05/review-of-low-profile-cold-plate-technology-for-high-density-servers/
- Yuruker et al., "Heat Transfer and Pressure Drop Correlations for Manifold Microchannel Heatsinks", Electronics Cooling, 2022: https://www.electronics-cooling.com/2022/10/heat-transfer-and-pressure-drop-correlations-for-manifold-microchannel-heat-sinks/
- Robinson, IEEE Trans. CPMT 32(2), 2009 (abstract): https://edepositireland.ie/handle/2262/31928
- Lee & Vafai, Int. J. Heat Mass Transfer 42(9), 1999 (abstract): https://portal.mardi4nfdi.de/wiki/Item:Q1973216
- Fibermall GB200 cold plate listing (vendor): https://www.fibermall.com/blog/nvidia-gb200-liquid-cooling-plate.htm
- QCT Qoolrack white paper for GB200 NVL72 (vendor): https://blog.qct.io/wp-content/uploads/2025/04/QCT-Qoolrack-Stand-Alone_Advanced-Liquid-Cooling-for-NVIDIA-GB200-NVL72-Systems.pdf
- Kong et al., J. Electron. Packag. 2025 (snippet): https://atsla.cau.ac.kr/wp-content/uploads/2025/09/73-Kong-et-al-JEP2025.pdf
- OCP Cold Plate Test Specification V1.0.0 (unreadable PDF): https://www.opencompute.org/wp-content/uploads/2026/10/OCP-Cold-Plate-Test-Specification-V1.0.0.pdf

### Follow-up
Read the full text of Kong 2024/2025, Jung 2020 and Robinson 2009; obtain the OCP documents in readable form; find a primary
NVIDIA or partner coolant specification; search for accelerator case-temperature limits and for equal-pumping-power comparisons.
(OCP documents, case-temperature limits and equal-pumping-power comparisons: superseded by second pass.)

## Third pass (2026-11-15, entrance effects, issue #12)
Full text read unless marked. PDFs fetched from the publishers' or authors' institutional pages and read with pypdf.

- **Muzychka, Y.S. and Yovanovich, M.M. (2002)**, "Laminar flow friction and heat transfer in non-circular ducts and channels,
  Part I: hydrodynamic problem", in *Compact Heat Exchangers: A Festschrift on the 60th Birthday of Ramesh K. Shah*, Grenoble,
  August 2002, pp. 123–130. Full text: Memorial University repository, https://hdl.handle.net/20.500.14783/9794 (copy of
  http://www.mhtlab.uwaterloo.ca/pdf_papers/mhtl02-11.pdf). Used: apparent friction f_app·Re_√A = [(f·Re_√A)² + (3.44/√L+)²]^½
  (Eq. 43), L+ = L/(√A·Re_√A), f·Re_√A from the first term of the rectangular-duct series (Eq. 32); Table 1 (exact and Eq. 32
  values for 0.001 ≤ ε ≤ 1); worked values L+_h = 0.059 (ε = 1) and 0.00083 (ε = 0.01) from Eq. 44. Stated accuracy ±10% or
  better for most duct shapes; parallel plates modelled as ε = 0.01. The model has no separate K(∞) term: Siegel's short-duct
  solution already carries the momentum change of the accelerating core. Source of Shah & London data: their book, not read here.
- **Muzychka, Y.S. and Yovanovich, M.M. (2002)**, "... Part II: thermal problem", same volume, pp. 131–139. Full text: Memorial
  University repository, https://research.library.mun.ca/2486 (now
  https://memorial.scholaris.ca/items/6a2d925d-d1d4-4904-b6a2-ef3e49d4c888). Used: Graetz model (Eq. 50) and combined
  entry model (Eqs. 51–52, m = 2.27 + 1.65 Pr^(1/3)), developed limit Nu_√A = C1·f·Re_√A/(8√π·ε^γ) (Eq. 31), flat-plate function
  f(Pr) for uniform flux (Eq. 48), constants of Table 2 (uniform flux: C1 = 3.66, C3 = 0.501; local C2 = C4 = 1, mean 3/2 and 2;
  γ = 1/10 upper bound, −3/10 lower bound); worked values z*_t = 0.0366 (H) and 0.0358 (T) for the circular duct (Eq. 53).
  Stated accuracy ±12% (Graetz) and ±15% (combined entry); valid 0.1 < Pr < ∞.
- **dos Reis, E. and Altemani, C.A.C. (1999)**, "Pressure drop and heat transfer in airflow cooled finned heat sinks using
  correlations", COBEM 1999 (15th Brazilian Congress of Mechanical Engineering). Full text:
  https://abcm.org.br/anais/cobem/1999/english/..\pdf\AACGEC.pdf (the URL as indexed). Used: polynomial fits to the laminar abrupt-contraction and
  abrupt-expansion coefficients of Kays (1950) for a flat duct and a square duct, interpolated linearly in aspect ratio (Eq. 5,
  Table 1); the pressure-drop sum ΔP = ρU²/2 (Kc + 4f·L/Dh + Ke) with an apparent friction factor (Eq. 2). Secondary source: the
  original Kays (1950), "Loss coefficients for abrupt changes in flow cross section with low Reynolds number flow in single and
  multiple-tube systems", Trans. ASME 72, 1067–1074, was **not** obtained, nor Kays & London, *Compact Heat Exchangers* (Internet
  Archive copy is lending-only). The subscripts of the Table 1 coefficients are lost in the PDF text; the order A0, A1, A2 is
  inferred from the row order and checked: the flat-duct expansion fit equals the momentum balance with a parabolic exit profile.
- **Qu, W. and Mudawar, I. (2002)**, "Experimental and numerical study of pressure drop and heat transfer in a single-phase
  micro-channel heat sink", Int. J. Heat Mass Transfer 45, 2549–2565, https://engineering.purdue.edu/mudawar/files/articles-all/2002/2002_1.pdf.
  Full text. Includes contraction and expansion losses in a measured micro-channel plate (Eqs. 18–22) with coefficients
  "close to unity" for their geometry; no correlation given. Not used for numbers.
- **Phillips, R.J. (1988)**, "Microchannel heat sinks", Lincoln Laboratory Journal 1(1),
  https://archive.ll.mit.edu/publications/journal/pdf/vol01_no1/1.1.3.microchannelheatsinks.pdf. Full text. Laminar apparent
  friction and developing Nu for rectangular channels are given only as figures; loss coefficients set to zero in the examples.
  Not used for numbers.
- **Johnson, B.J. (2004)**, "Pressure losses for fluid flow through abrupt area contraction in compact heat exchangers",
  undergraduate research report, University of Washington, https://faculty.washington.edu/finlayso/che499/Bryan_Sp04.pdf. Full
  text. 2D FEMLAB contraction coefficients against the Kays & London "Laminar" line: 17–37% different at Re = 100 depending on σ.
  Unreviewed student work; noted as a warning that the laminar Kc depends on Re, not used for numbers.
- **Wanted, not obtained:** Shah & London (1978) tables of apparent friction and developing Nu for parallel plates and
  rectangular ducts (book); Shah (1978), "A correlation for laminar hydrodynamic entry length solutions for circular and non-circular ducts", J. Fluids
  Eng. 100, 177–179; Kays (1950);
  Muzychka & Yovanovich (2009), J. Fluids Eng. 131, 111105 (no open copy found). Phillips's MIT thesis (1987, DSpace handle 1721.1/14921)
  could not be fetched (rate-limited).

## Fourth pass (2026-11-15, incremental pressure drop K(∞), issue #12)
Looked for a tabulated K(∞) for parallel plates or rectangular ducts by aspect ratio. Full text read unless marked.

- **Ray, B., Durst, F. and Ray, S. (2017)**, "Pressure drop and flow development in the entrance region of micro-channels with
  second order velocity slip condition and the requirement for development length", arXiv:1707.04947,
  https://arxiv.org/pdf/1707.04947. Finite-volume Navier–Stokes solves of pipe and parallel-plate channel flow from a uniform
  inlet, 10⁻² ≤ Re ≤ 10⁴. K(x) = 2(Δp_x − Δp_fd)/(ρu_av²) (their Eq. 17); K_fd = K0/[Re(1 + K2·Re)] + K1 (Eq. 24). **Used:**
  Table 2, channel, Kn = 0.0001, C2 = 0: K0 = 80.3390, K1 = 0.6802 (Re on Dh = 4b, b the half gap). K1 is taken as K(∞); the K0
  term is not used (see ASSUMPTIONS P9). The same table gives K1 = 1.2655 for the pipe. Preprint; journal version not checked.
- **Muzychka, Y.S. and Yovanovich, M.M. (2009)**, "Pressure drop in laminar developing flow in noncircular ducts: a scaling and
  modeling approach", J. Fluids Eng. 131, 111105 (copy at https://fluidi.mas.bg.ac.rs/mfPhD/jupyter/lesson-1/links/JFG111105.pdf;
  wanted in the third pass). States Shah's model with K(∞) and C tabulated per geometry (Eq. 3) and argues K(∞) is redundant
  for the apparent-friction form; no K(∞) values tabulated. Not used for numbers.
- **du Plessis, J.P. and Collins, M.R. (1992)**, "A new definition for laminar flow entrance lengths of straight ducts", N&O
  Joernaal, September 1992, pp. 11–16, https://scielo.org.za/pdf/rd/v8/02.pdf (scanned; read as page images). Tables of fRe
  and entrance lengths from Shah & London for rectangular and annular ducts; L+_K given, K(∞) values not. Not used for numbers.
- Definitions only, no values: Teng et al., "Fluid dynamics in microchannels" (InTech, 2012); Sahar et al. (2017), Appl. Therm.
  Eng. 115, 793–814 (refers to Shah & Sekulic for K(∞)); Ma et al. (2018), Micromachines 9, 87; Duan et al. (2019),
  Micromachines 10, 80; Kandlikar et al., *Heat Transfer and Fluid Flow in Minichannels and Microchannels* (publisher preview,
  nomenclature only).
- **Wanted, not obtained:** Shah & London (1971), Stanford report AD0736260 on DTIC (has the rectangular-duct fRe, K(∞), L+
  table; download refused here); Steinke & Kandlikar (2006), Int. J. Therm. Sci. 45, 1073–1083 (paywalled); the MDPI 2023
  Micromachines entrance-length paper (access refused).

## Fifth pass (2026-12-24, representative plate, SPEC Amendment 5)
Opened and read for the numbers quoted. Values marked "read off a plot" carry ±0.5 mK/W unless stated.

**What a 1 kW test looks like**
- **OCP OAI System Liquid Cooling Guidelines** (March 2023, link in the second pass): main chip of a 1,000 W module "roughly 60~80W/cm^2"; lid
  temperature "monitored at the top center of the copper lid, which is recommended to maintain below 75C". Fig. 7, four plates at 1.5 L/min, PG25,
  read off the plot: 21.1, 21.1, 22.3, 22.3 mK/W.
- **OCP Cold Plate Test Specification V1.0.0** (2026): "Fluid temperature typically 45°C ± 2°C"; particles under 50 µm; no pressure-drop limit.
  https://www.opencompute.org/wp-content/uploads/2026/10/OCP-Cold-Plate-Test-Specification-V1.0.0.pdf
- **Shahi et al. (2023)**: 1 kW even over 50 × 50 mm, PG25; 25.3 mK/W and about 5 kPa near 1.5 L/min, read off the plots.
  https://par.nsf.gov/servlets/purl/10537461
- **Heydari et al. (2024)**: three plates at 550 W, 21.9, 23.5 and 25.3 mK/W, read off the plot. https://par.nsf.gov/servlets/purl/10529800
- **Martinez et al. (2024)**: two plates, 17.3 and 28.4 mK/W, read off the plot; different definitions of the resistance differ by 42.9% on
  average. https://par.nsf.gov/servlets/purl/10537555
- **Martinez, Caceres and Ortega (2025)**, "Experimental Validation of the Effectiveness-NTU Approach for Single-Phase Liquid Cold Plates and a
  Consistent Definition of Thermal Resistance", preprint. Used for the size of its ceramic heater only, 35.3 × 35.3 mm.

**Measured plates with published fin sizes**
- **Pinkus et al. (2026)**, Int. J. Heat Mass Transfer 256, 128080, https://doi.org/10.1016/j.ijheatmasstransfer.2025.128080 (open copy
  https://www.osti.gov/servlets/purl/3375134): straight 0.5 / 0.5 / 4 mm fins against long diamond pins, copper and copper-tungsten, 1 kW over 75 × 75 mm,
  water. Section 4.3: beyond 2 L/min the diamond pins "achieve between 9 % and 20 % lower thermal resistance than the straight-fin
  microchannel, for the same pressure drop"; section 5: at 3.3 kPa, 19.8% in copper and 9.1% in copper-tungsten. At equal flow they need more pressure
  ([summary by the authors](https://www.electronics-cooling.com/2026/04/high-performance-copper-tungsten-cold-plates-for-direct-to-chip-single-phase-liquid-cooling/)).
  The best pins are 1 mm wide and 4 mm long with 0.5 mm gaps. Our plan-view sweep had no such shape. Figure 12A and table 5 are the reference for
  `validation/measured_plates.py`. The article is CC BY-NC-ND, so its figures are not reproduced here.
- **Radmard et al. (2023)**, J. Electron. Packag. 145, 021001, https://par.nsf.gov/servlets/purl/10435668: split flow, 0.232 mm gaps, 0.076 mm fins,
  2.29 mm tall, 0.7 mm base, 25.4 mm heater, water; 6.2 kPa across the plate at 1.46 L/min with the fittings subtracted, read off the plot.

**Flow path, fins, interface**
- **Kisitu and Ortega (2023)**, 3D laminar CFD of split and side-to-side flow with the same fins: fin pressure drop about four times lower, resistance
  3–12% higher, read off the plots. https://par.nsf.gov/servlets/purl/10447506
- Split flow in use: Google TPU plates (https://hc2025.hotchips.org/assets/program/tutorials/HC2025.T1DCRacks.S3.Padilla.pdf, slide 8); CoolIT
  Split-Flow brief (2024, vendor). No published measurement was found that compares both paths with the same copper fins in single-phase flow.
- Skiving: MES Inc. (October 2026), C11000 fins from 0.15–0.20 mm, 0.25–0.40 mm more comfortable for yield, pitch at least 0.30–0.40 mm, height 25–30 × thickness comfortable, gaps under about 0.15 mm hard to clean
  (https://mesinc.net/why-a-thin-skived-fin-can-cost-up-to-3-more-aspect-ratio-limits-for-data-center-cold-plates/, vendor, "not guaranteed limits").
  Fallahtafti et al. (2024), commercial plate 0.10 / 0.10 / 3 mm (https://par.nsf.gov/servlets/purl/10529789).
- Coolant filters: 25–50 µm in the main flow (OCP PG25 guidelines, September 2026,
  https://www.opencompute.org/wp-content/uploads/2026/10/OCP-PG25-Guidelines-V1.0.0.pdf).
- Interface: Honeywell PTM7950 data sheet, 0.040 K·cm²/W at 40 psi and 0.057 at 10 psi, read off the chart
  (https://gzhls.at/blob/ldb/e/0/a/8/fe3a295a703189bd8f3592683e9203177563.pdf); Narumanchi et al., NREL/CP-540-42972 (2008), 0.07–0.115 on older phase-change
  materials at 25 psi; Mohanty and Nguyen, IMAPS 2024, 0.23 at 10 psi and 0.15 at 25 psi for an unnamed product
  (https://imapsource.org/article/129758.pdf).
- A real plate at 1.5 L/min: 8.2 kPa for a GB300 GPU plate, coolant not stated, sponsored article
  (https://www.storagereview.com/review/msi-xpertstation-ws300-thermals-why-a-1300w-gb300-does-not-throttle-on-a-desk).

## Sixth pass (2026-12-31, tests for fine channels and pins)
Searched with Semantic Scholar, OpenAlex and web search. No downloadable data set of a copper cold plate in single-phase flow was found. Read for geometry, conditions and errors:
- **Lee, Garimella and Liu (2005)**, Int. J. Heat Mass Transfer 48, 1688-1704, https://docs.lib.purdue.edu/coolingpubs/7: copper channels 0.194 to 0.534 mm wide, water. Compared in
  investigations/007. The wall thickness between channels is not given.
- **Siu-Ho (2007)**, thesis, University of Hawaii, https://scholarspace.manoa.hawaii.edu/items/545b8e62-40f1-47dc-a9fb-8640f85f570e: 0.2 mm square copper pins, water. The candidate for investigations/020.
- **Martinez, Caceres and Ortega (2024)**, J. Electron. Packag. 146, 041118, https://par.nsf.gov/servlets/purl/10537555: the plate of Ortega et al. (2022) again, on a 50 x 50 mm heater. Gives 120 channels, no base
  thickness, and an interface that is a large part of the result.
- **Sahar et al. (2016)**, Appl. Therm. Eng. 93, 1324-1336: 25 copper channels, 0.297 x 0.697 mm. Not used. The authors' own model with conduction in the copper missed their data, which they put down to the even heat flux assumed when the data were worked up.
- **Al-Neama et al. (2017)**, Appl. Therm. Eng. 116, 709-723, https://eprints.whiterose.ac.uk/id/eprint/111922/: 1 mm channels, too wide to say anything about the pick.

## Seventh pass (2026-12-31, checking CFD and turbulence in pins)
- How meshes, solves and comparisons are checked: the sources are at the end of `docs/CFD.md`.
- **Rasouli et al. (2018)**, https://www.osti.gov/servlets/purl/1828578: in rows of diamond pins the wakes were seen to shed only with the pins at least two pin widths apart to the side.
- **Vangeffelen et al. (2024)**, https://arxiv.org/pdf/2404.17450, and the others found on pin arrays give no single Reynolds number above which every pin array needs a turbulence model. 200 in `docs/CFD.md` is our own limit.
- **Pinkus et al. (2026)**, read again: steady k-omega SST for the whole plate, about 45 million cells, average y+ 1.5, water properties at 60 °C, plenums included. Their largest error in resistance is 11.6%. Their pressure drop is
  14, 31 and 37% off on average on the three pin layouts, which they put down partly to tubing and bends that they left out.

## Eighth pass (2027-01-01, cutting tolerances and tip clearance for copper fins, investigation 018)
Read in full. No public standard or major Western fabrication guide gives a universal finished clear-gap tolerance for 0.2 mm skived copper fins; the figures below are vendor capability sheets and one saw-cut lab measurement.

- **Jindu Tech**, "Custom Skived Fin Heat Sink Manufacturer", https://jindutech.com/skiving-fin-heat-sinks/ (vendor, C11000/C10100 copper 0.1–2.0 mm, microskiving 0.1–0.2 mm): Table 7 lists **fin pitch ±0.02 mm** (optical comparator), **fin height ±0.05 mm** (CMM / 2.5D projector), fin count ±1–2, secondary CNC ±0.005 mm; no separate fin-thickness or clear-gap tolerance stated (CNC-cut/etched channels listed as ±0.1 mm).
- **Good Gi**, "Custom Skived Fin Heat Sink SKF", https://www.goodgitube.com/en-gb/skived-fin-heat-sink (vendor, C1100/C1020 copper cold-plate fin stacks, 0.05–0.5 mm pitch): **skiving tolerance ±0.02 mm**, cleanliness to 50 µm, explicitly caveated as manufacturing capability rather than standard-product specification.
- **XINXIANG**, "Copper Skived Fin Heat Sinks: Manufacturing & QC Guide" (November 2026), https://heat-sinks.com/copper-skived-fin-heat-sink-manufacturing/ (vendor): explicitly cautions that CNC skiving machine repeat-positioning accuracy (< 0.02 mm on WH-7016 / WH-3010) is **not** a finished fin-thickness or fin-pitch tolerance; gives no universal tolerance without first-article sampling.
- **Thermal Machinery**, CT-SKV-600 CNC Skiving Fin Heat Sink Machine specification, https://thermalmachinery.com/cnc-skiving-fin-heat-sink-machine-for-copper-aluminum/ (equipment spec, coarser copper fins 0.3–1.5 mm, pitch 1–5 mm): **fin thickness tolerance ±0.05 mm**, **fin height tolerance ±0.1 mm**.
- **Boyd / Eaton** (May 2025), *Heat Sink Fabrications Guide*, https://www.eaton.com/content/dam/eaton/products/thermal-management-solutions/documents/eaton-boyd-guide-to-heat-sink-fabrications-technical-paper.pdf, and **Cofan Thermal** (2025), *Skived Fin Heatsink Overview*, https://www.cofanthermal.com/wp-content/uploads/2025/08/Cofan_skived_fin_heatsink.pdf: copper skiving down to 0.1 mm fin and 0.1 mm gap; no numeric tolerances published ("Contact Factory for Tolerances").
- **Lee, Garimella and Liu (2005)** (already in sixth pass), https://docs.lib.purdue.edu/cgi/viewcontent.cgi?article=1010&context=coolingpubs: copper channels down to 194 µm cut with a CNC jeweler's saw; dimensional uncertainty **±15 µm (±0.015 mm)** (section 2).
