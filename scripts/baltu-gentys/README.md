# Baltų gentys XI–XII a. (istorinis režimas, rinkinys `gentys` faile data/istorija-v2.json)

Ribos atsektos iš lietuviško istorijos atlaso schemos „Baltai 11–12 a.“ (ekrano nuotrauka `ref.png`, į repozitoriją nededama):
1. `georef.py` – nuotraukos pririšimas prie koordinačių (tinklelio sankirtos, pakrantės, ežerai) → `geo.json`.
2. `classify.py` – kiekvieno taško gentis pagal legendos spalvas → `lab.npy`.
3. `build.py` – suliejimas, ribų išlyginimas, poligonai (pilnas plotas ir „kietas“ branduolys be brūkšniuotų mišrių plotų).
4. `final.py` – apkarpymas sausuma (Natural Earth, `land.json`), bendrų ribų supaprastinimas (shapely.coverage_simplify).
5. `out.py` – genčių aprašai, mišriai gyvenami plotai (lt=8) ir žemių pavadinimai (lt=9) → `g1200.json`.
Paleidžiama iš katalogo su `ref.png` ir `land.json`.
