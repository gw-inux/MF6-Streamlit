# Numerical engines for the Pumping Lab

The MODFLOW binaries come from the UZF Lab v0.2.3 and MODPATH 7 comes from the MT3D 2D Lab v0.6.5. Both use release **30.0** of [MODFLOW-ORG/executables](https://github.com/MODFLOW-ORG/executables/releases/tag/30.0). The table below identifies the builds distributed by that repository.

### Source archives

- Linux: https://github.com/MODFLOW-ORG/executables/releases/download/30.0/linux.zip
- Windows 64-bit: https://github.com/MODFLOW-ORG/executables/releases/download/30.0/win64.zip

SHA-256 hashes were checked against the source lab manifests. Linux programs were exercised in the numerical tests. The full review package also contains the Windows builds. These were checked by hash only. The Streamlit distribution contains only the Linux builds, stored as individual gzip files. The app expands the required engines in the private run directory, checks the uncompressed hashes below and removes the files with the run directory.

| File | Version from executable release metadata | SHA-256 |
| --- | --- | --- |
| `linux/mf6` | 6.8.2 | `16bd7ea66b1d8440af4168619f5bcc4518e69da4814ef4ceadb2b3407e1a0082` |
| `linux/mfnwt` | 1.3.0 | `fb3c66303c270e9ef2753d1057a7bda8c9f60eeda0f43a9c1afe4d679b8ec33d` |
| `win64/mf6.exe` | 6.8.2 | `09c165cc0b3e0a74f72aac797531817cb1f4bea0303df95acedb2139cf59695d` |
| `win64/mfnwt.exe` | 1.3.0 | `c92be7b81f357ece24f67ae40927d7358a57bdb018f591702f7311f2ba8e3861` |
| `linux/mp7` | 7.2.001 | `097afea8dc8bec3b69765ada3f91f8d6728210de445f4c0b3c31be1dacf747a1` |
| `win64/mp7.exe` | 7.2.001 | `6ee8070d6c4310cac1d34e585b57b8b67f3e348a8ae1d1ed4eff1d8ba16db43b` |

### Original software and documentation

- [USGS MODPATH 7](https://pubs.usgs.gov/publication/ofr20161086)
- [USGS MODFLOW 6](https://www.usgs.gov/software/modflow-6-usgs-modular-hydrologic-model)
- [USGS MODFLOW-NWT](https://www.usgs.gov/software/modflow-nwt-a-newton-formulation-modflow-2005)

MODFLOW software is distributed in the public domain by the USGS, subject to its stated software disclaimers. The application code is separate from the numerical engines. For exact release build provenance and original disclaimers, follow the repository and USGS links above.

The bundled `MODFLOW6_LICENSE.txt` reproduces the disclaimer and license information printed by this exact MF6 executable, including notices for incorporated libraries.
