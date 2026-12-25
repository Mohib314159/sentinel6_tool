# What the four sources say, and what we took from them

Read on 2026-12-25. "Taken" is what changed our code. Nothing here gives us access to ESA or contractor software, and this project does not reproduce their study.

| Source | What it says | Taken |
|---|---|---|
| ESA vacancy 21178, "Performance Analysis Support for Sentinel-6 Next Generation" | The task is "extending and improving the performance software tool for engineering and geophysical parameters" and "analysis and comparison of different performance parameters" | A tool that another engineer can extend, whose output is a comparison of two options |
| ESTEC presentation, slide 14 | Lists studies feeding the next mission, among them one on altimeter and radiometer performance "based on a data-drive approach (DPAAR)" (their spelling) | Use measured echoes first |
| ESTEC presentation, slide 15 | DPAAR rests on "state-of-the-art models, data from in-flight altimeters", among others. isardSAT is prime contractor | Keep measured and simulated evidence side by side and apart |
| ESTEC presentation, slide 13 | Spacecraft options (mass, power, antennas) | Nothing. Orbit and spacecraft design are outside this project |
| DPAAR chapter, sections 2 and 3.1.1, [10.1007/1345_2026_398](https://link.springer.com/chapter/10.1007/1345_2026_398) | **Seen only as search excerpts.** A parametric model gives fast first uncertainty estimates for given configurations. An error covariance matrix is computed for the retracked parameters, from thermal noise and speckle. Range uncertainty is then combined with corrections into a sea-surface height uncertainty | Parameter sweeps over noise and echo shape; covariance instead of an assumed square root of n; a range error stated as a height error of opposite sign. We stop there and claim no total height uncertainty |
| isardSAT project page | **Seen only as search excerpts.** The project uses observations rather than simulations only. isardSAT leads it, with NPL and Fluctus | Same as slide 15 |

**Not read in full.** The Springer page answered every automated request with "503" and the isardSAT page with "429". The chapter's covariance is between the parameters of one echo. Ours is between neighbouring echoes along the track. We have not checked how the chapter treats that, so we do not say.

Presentation: "Sentinel 6 Next Generation", OSTST workshop 2025, [PDF](https://ostst.aviso.altimetry.fr/fileadmin/user_upload/OSTST2025/Presentations/WKS2025-The_Sentinel-6_Next_Generation_Copernicus_Altimetry_Mission__Enhancing_Continuity__Performance_and_Observational_Capabilities.pdf). Vacancy: [jobs.esa.int](https://jobs.esa.int/job/Noordwijk-Intern-in-the-Future-Missions-and-Architecture-Department-Microwave-Instruments-Section/1452877933/).
