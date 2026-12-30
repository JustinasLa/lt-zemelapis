#!/bin/bash
# Vienkartinis Infostatybos atvirų duomenų patikrinimas (smėlio dėžė get.data.gov.lt nepasiekia). Rezultatai – į šaką zonda-rez.
B=https://get.data.gov.lt/datasets/gov/ssva/infostatyba/Statinys
mkdir -p out
curl -s -m 60 -w "\nHTTP %{http_code} %{size_download}B %{time_total}s\n" "$B?limit(3)" > out/limit3.json
curl -s -m 120 -w "\nHTTP %{http_code} %{time_total}s\n" "$B?select(kadastro_nr,dokumento_kategorija,dok_tipo_kodas,dokumento_reg_data,statybos_rusis,statinio_pavadinimas,statinio_paskirtis)&limit(20)" > out/select.json
curl -s -m 120 -w "\nHTTP %{http_code} %{time_total}s\n" "$B?kadastro_nr=\"4140/0400:192\"" > out/filtras.json
# srautinio CSV greitis: 60 s atsisiuntimo
curl -s -m 60 -o out/csv60.csv -w "HTTP %{http_code} %{size_download}B %{time_total}s\n" "$B/:format/csv?select(kadastro_nr,dokumento_kategorija,dok_tipo_kodas,dokumento_reg_data,statybos_rusis,statinio_pavadinimas,statinio_paskirtis)" > out/csv60.txt
wc -l out/csv60.csv >> out/csv60.txt; head -c 3000 out/csv60.csv > out/csv60-pradzia.csv; rm out/csv60.csv
