# Freeze record

Frozen at (UTC): 2026-12-08T03:51:18Z  
Analysis mode: descriptive  
prereg.yaml SHA-256: `26c227a29243a9ca271a787ff909a527b4b7d93a0813882e405159042b231320`

Any change to a file below after this point must be logged in `outputs/deviation_log.md` before the affected analysis is run. `python scripts/freeze.py --verify` checks every hash.
Data viewed before the freeze are listed in `docs/DATA_ACCESS_LOG.md` (hashed below).

## Open items at freeze

- analysis mode descriptive: coding-limited rule(s) fail with every RC case in the period reviewed: total_rc_events_in_panel = 40.0 (threshold 50.0)
- stop rule failed: total_rc_events_in_panel = 40.0 (threshold 50.0)
- stop rule failed: event_weighted_x_missing_share = 0.6 (threshold 0.35)
- stop rule failed: sim_median_ci_ratio_per_sd:emp_growth_l1 = 3.349882419144534 (threshold 2.0)
- stop rule failed: sim_median_ci_ratio_per_sd:wage_growth_l1 = 3.264792402532664 (threshold 2.0)
- second-coder agreement not computed (scripts/second_coder.py); report this in the README limitations as the main measurement limitation

## Configuration and manual coding

| path | sha256 |
|---|---|
| config/prereg.yaml | `26c227a29243a9ca271a787ff909a527b4b7d93a0813882e405159042b231320` |
| config/lexicon.yaml | `fd8e555852c7c85494486bb737d052c80c683bfe68b68409a369083f9596c511` |
| docs/DATA_ACCESS_LOG.md | `e73cb74b39b07ef9b8e483d8dffdda6a3cdbb0f2f029244e33ef649d87bc1726` |
| data/manual/assist_blind.json | `da4f74766684446758f2048c0788f7a0f5769bf99092b410b5afa68850f1243d` |
| data/manual/assist_sealed.b64 | `7012b2d1dd4dc0bdb98f9ee9408178c4739d49a64cf177d4e95ae22ec14fa57d` |
| data/manual/assist_suggestions.csv | `32a7bdde50d1056201d72d47ece01e526517381f5784966c4182df8f2d92386e` |
| data/manual/county_overrides.csv | `d4491ad51b9a5917434afa67d20ca9e49ec6d8cb93381a7d7d1679b22552f9dc` |
| data/manual/employer_naics_seed.csv | `1c6cf6974ce15db15328fc775ad317653f536a93140a41f9b81b9761743ab320` |
| data/manual/naics_review.csv | `22daca4419caf2875cef686362fe721e599fac6c0b3ec6a221f2b01823c56386` |
| data/manual/naics_review_RC_RM.xlsx | `524dbfc9c49174d91d9e130d96f8b30344bdbb31326c1d6841a2e1df07a075d4` |

## Raw inputs (from data/raw/MANIFEST.csv)

| path | bytes | sha256 |
|---|---|---|
| data/raw/cpi/bls_cpi_2012_2021.json | 30577 | `ac266bd89a8027a76358c1c2fa959614f1e7d14986de2e321ff7307a317f743a` |
| data/raw/cpi/bls_cpi_2022_2025.json | 17442 | `1ed570a01af22d8032b9676b6378d2dc23ffa31a1b355e28a8bd2da0dc9b62ec` |
| data/raw/geo/national_county2020.txt | 126639 | `9f6e5f6eb6ac2f5e9a36d5fd01dec77991bddc75118f748a069441a4782970d6` |
| data/raw/geo/national_place_by_county2020.txt | 2736928 | `9996494d33cf6ee4527491508aa1b8dae85dcff3a979886e19b0b375e5d06ec6` |
| data/raw/geo/tab20_zcta520_county20_natl.txt | 6821287 | `3ed41278d637dc249e0323306f68be8a6c234e3090f4de88ef328dee71aeaaaf` |
| data/raw/nlrb/nlrb.db.zip | 186410717 | `0d907980b3af371a6c6b81ffdfad70e248c3d9be47e9e00bf4c2e45f7eba93fb` |
| data/raw/nlrb_petitions/docket/04-RC-127744_Decision_and_Direction_of_Election_4dd0a33d.pdf | 571949 | `568e20b6ca96e0f574afee9ab44d2adb2db3eca9157ba44cda1b53c4e7350a7a` |
| data/raw/nlrb_petitions/docket/04-RC-193810_Decision_and_Direction_of_Election_64e0f7f5.pdf | 228875 | `dd997d2449b54c82ad4d471a9d0d1acda02ae5c4a8b39a19b2c9fcb4ade06266` |
| data/raw/nlrb_petitions/docket/07-RC-167851_Decision_and_Direction_of_Election_403e76b1.pdf | 113433 | `fd98ef03200280bd61f6aa4a540fd97e6c190abaa607905d0392e63c8c44557c` |
| data/raw/nlrb_petitions/docket/10-RC-098046_Decision_and_Direction_of_Election_cada1f36.pdf | 213605 | `ef56159810a32f67ca4b21279eed230ce5833ef228a459c5ed28fe838da153fd` |
| data/raw/nlrb_petitions/docket/10-RC-101166_Decision_and_Direction_of_Election_2a720bbc.pdf | 204145 | `743c5841cec51443822c676ad2784e124ceff136f430d5b7d05c93eec7e7dc49` |
| data/raw/nlrb_petitions/docket/10-RC-104875_Decision_and_Direction_of_Election_7b08b8fe.pdf | 49602 | `b86cb3a3152d3fcbd50eefa97b853dd9c5cd4954157f157af322d27b6cfae836` |
| data/raw/nlrb_petitions/docket/10-RC-107212_Decision_and_Direction_of_Election_9bac8e10.pdf | 605184 | `3fe1840b9c16c3d40410b465961b71a489b019f344e219ccf6005e45b965a1a8` |
| data/raw/nlrb_petitions/docket/10-RC-124620_Decision_and_Direction_of_Election_75b5b3b3.pdf | 648108 | `13f591b63345f170ec8744eed5fdaa3751ae588a5f1e43ad58092b0de95910af` |
| data/raw/nlrb_petitions/docket/10-RC-125988_Decision_and_Direction_of_Election_06c74a9e.pdf | 175077 | `083588a2bc1934c6e46f01cb396b71e9fc6cb64f0f4886a9995e71fa5ff7eed2` |
| data/raw/nlrb_petitions/docket/10-RC-126849_Decision_and_Direction_of_Election_c352956f.pdf | 1115678 | `1fe3aed1f5f8fd2f5db7797afdfeb21239d3ce5449776380784dc36574247d47` |
| data/raw/nlrb_petitions/docket/10-RC-127658_Decision_and_Direction_of_Election_5d27e78a.pdf | 125166 | `f42d8d1fa0fd7a7be67019c10a8655ba401bd3577341ef92ddcdb9dade17afc3` |
| data/raw/nlrb_petitions/docket/10-RC-133990_Decision_and_Direction_of_Election_b7dccd78.pdf | 268764 | `0f16f8a2d5b79c7e9649fd7978dd9a906935d5a8156dc10c62278ce596558155` |
| data/raw/nlrb_petitions/docket/10-RC-136185_Decision_and_Direction_of_Election_ce10f977.pdf | 805555 | `a0a518c82d6193b0323f6adb953c7ec30ee60fd293f9b04b1c4c836ca5316f59` |
| data/raw/nlrb_petitions/docket/10-RC-138126_Decision_and_Direction_of_Election_305b0c4a.pdf | 798277 | `d6821ad391ac7176a329e852c82a137dc52b869c2bc05befcdf8a65fdf767a99` |
| data/raw/nlrb_petitions/docket/10-RC-144239_Decision_and_Direction_of_Election_98a9dbe2.pdf | 179341 | `819b2ba69ffeb2762a5d67b835923bd908e9dab66b287af7b4d2c3924dececc5` |
| data/raw/nlrb_petitions/docket/10-RC-162530_Decision_and_Direction_of_Election_a5c58196.pdf | 215501 | `35d922676daf87ae31155e1e0e50d2a5974162cea2c5dc1c4b49285dfee3e581` |
| data/raw/nlrb_petitions/docket/10-RC-163795_Decision_and_Direction_of_Election_0b54587f.pdf | 132086 | `53bdc10209cfce97c86fffcb4d21b7d2805f74da4153f484c5d773b76088ded8` |
| data/raw/nlrb_petitions/docket/10-RC-164788_Decision_and_Direction_of_Election_9e9a9e44.pdf | 187471 | `4c3b3404725a9575fa54914520eb153d4985c9b33a8511783720507a9ed7938f` |
| data/raw/nlrb_petitions/docket/10-RC-177640_Decision_and_Direction_of_Election_f54a1f06.pdf | 133489 | `0bb05c385d8f8b005fbbdc68833ec60882a38b3d38910d7d8076ec67f72a6912` |
| data/raw/nlrb_petitions/docket/10-RC-187957_Decision_and_Direction_of_Election_5807fbb1.pdf | 300318 | `13b51dfbf83d96de4642f64a3de54b6a4de2fa2c240068e09911b7d634b06fa4` |
| data/raw/nlrb_petitions/docket/10-RC-193205_Decision_and_Direction_of_Election_5fc2127a.pdf | 307470 | `b4b4b65702c4cfd6fd3f80c45fb3caac9378714fe9dc91217426a1fe937125c8` |
| data/raw/nlrb_petitions/docket/10-RC-194843_Decision_and_Direction_of_Election_e14d8f75.pdf | 430411 | `1b3c7683159d6926992c55976860e4aadf6fc8c4f46d7118b86f5266c90ebe41` |
| data/raw/nlrb_petitions/docket/10-RC-195759_Decision_and_Direction_of_Election_dff15430.pdf | 212520 | `80f7b7fc7c1bc52cce7fac7eb172adc267602c0cbecffce577204b5b7f605d6e` |
| data/raw/nlrb_petitions/docket/10-RC-201957_Decision_and_Direction_of_Election_981c6656.pdf | 167326 | `a74152df61734fcb20d6d25105cea8077ec4e2af1619d9b963f725a52b9523f5` |
| data/raw/nlrb_petitions/docket/10-RC-215878_Decision_and_Direction_of_Election_a88c88bc.pdf | 301178 | `74beaecd759a2525fbe7ed697f880757cc89b58946da60ac4389ee31891bc07f` |
| data/raw/nlrb_petitions/docket/10-RC-226135_Decision_and_Direction_of_Election_2fbaf112.pdf | 126328 | `dd9121128720592532c6eb267454759fd92b83d7a354b527bae54b2c3b61b099` |
| data/raw/nlrb_petitions/docket/10-RC-230018_Decision_and_Direction_of_Election_6a10c9ea.pdf | 319720 | `3d18e1f7311ee4b5705ca5a5f5fef75abc9671c18898243a53e6db0623de0654` |
| data/raw/nlrb_petitions/docket/10-RC-231745_Decision_and_Direction_of_Election_8071bf85.pdf | 283746 | `13c42e65504f12e9004fbff0b5713a4580dc322dfb1ab0f8d597526994ec4866` |
| data/raw/nlrb_petitions/docket/10-RC-238289_Decision_and_Direction_of_Election_7b9e24d9.pdf | 237549 | `5a2cb7006eeb592eb1bfcd616a744e397083c513933157e5e9fcd29db64aca6c` |
| data/raw/nlrb_petitions/docket/10-RC-238326_Decision_and_Direction_of_Election_529893a5.pdf | 277390 | `ae441759212f736a57bd1f8322b398c4ef883e0ebb0e731e903e9c53ece56290` |
| data/raw/nlrb_petitions/docket/10-RC-238340_Decision_and_Direction_of_Election_7bc4a74d.pdf | 246033 | `5a307795b392c95a13ebc429b9640ef51e4885428af663e245c7e876dd72e520` |
| data/raw/nlrb_petitions/docket/10-RC-245252_Decision_and_Direction_of_Election_a0510e84.pdf | 163513 | `6e9279370ff75f7352a7509727693ee9749b53031b8caa0260bb56d999526f1a` |
| data/raw/nlrb_petitions/docket/10-RC-257615_Decision_and_Direction_of_Election_aa2c62be.pdf | 264249 | `ad5fffc29f5d44cd034f55dc4b35e724551efa084d561d3757c156946005fe19` |
| data/raw/nlrb_petitions/docket/10-RC-263025_Decision_and_Direction_of_Election_19783eeb.pdf | 167443 | `6f5fab69ca16cba517ea9b9d371e84baf2243a96db5a86f1dd7a9c42f6a45ea1` |
| data/raw/nlrb_petitions/docket/10-RC-265324_Decision_and_Direction_of_Election_f9424833.pdf | 183599 | `b3290c273260eedc2ecd2e871c28813aec68a7734a8f427b2eb9482d04689424` |
| data/raw/nlrb_petitions/docket/10-RC-265325_Decision_and_Direction_of_Election_6f43ecb1.pdf | 189301 | `b7c1265823f51002a45c78f37981099b44bb6f04d157ba42ce6ca6065665b774` |
| data/raw/nlrb_petitions/docket/10-RC-266983_Decision_and_Direction_of_Election_d13fa09e.pdf | 213404 | `c49b804dc5aaf8b9ca6606ef606f7786bb7fd2a4b63a4a3fdf7ecf6a58ae4273` |
| data/raw/nlrb_petitions/docket/10-RC-267373_Decision_and_Direction_of_Election_d34bfb14.pdf | 161843 | `d721c5eeb0099fc7712df8318ca6ca97f2c7cd7a1a0072893507a8c4f31cdc82` |
| data/raw/nlrb_petitions/docket/10-RC-269250_Decision_and_Direction_of_Election_5c5e1a47.pdf | 170246 | `d5ec515598b63e2a5fb5dba757fe1172f265dff31a26326f77e68dd5ea8ea06e` |
| data/raw/nlrb_petitions/docket/10-RC-269250_Signed_RC_Petition_ba38da46.pdf | 428612 | `a5b78fb1f9af0f99bca8241110c04f9612f51a5c59ed2f0e182bc21f82f297dc` |
| data/raw/nlrb_petitions/docket/10-RC-273024_Decision_and_Direction_of_Election_3a14eb03.pdf | 364176 | `056453b1e9aa1106c13165ec7cf827c355da6834554dd820722e09ebc9dcf757` |
| data/raw/nlrb_petitions/docket/10-RC-274633_Decision_and_Direction_of_Election_65aaa33e.pdf | 961109 | `c39d55118b4a3c56a87aad8e1c575ff20cb482321b9b438bd3318991e1eddc8e` |
| data/raw/nlrb_petitions/docket/10-RC-276292_Decision_and_Direction_of_Election_bbe56ffd.pdf | 294378 | `a5d5949c16a09ea27566068d8fed033acaa782ca0c4227680c9b86b51448748e` |
| data/raw/nlrb_petitions/docket/10-RC-281058_Decision_and_Direction_of_Election_0470909d.pdf | 366253 | `5b01fae475fcb2a4957a5901ad424daf7e686280f3b385ecd29be3f819338342` |
| data/raw/nlrb_petitions/docket/10-RC-284945_Decision_and_Direction_of_Election_d186e7d9.pdf | 229579 | `031e61c777112045f629fa3aa9ca96fdc9046b85f8b33b99457b118660564605` |
| data/raw/nlrb_petitions/docket/10-RC-286648_Decision_and_Direction_of_Election_0207d55a.pdf | 335784 | `c8f8849ed0740a534a5971632ffc7eb6b943f8ad8eae67f7ae26c084620db5f6` |
| data/raw/nlrb_petitions/docket/10-RC-288098_Decision_and_Direction_of_Election_8fbadc72.pdf | 606181 | `9f7a95137c23aa5b68905e6e3b671c4afa37a550a4532b7684a2e4f3580bf89c` |
| data/raw/nlrb_petitions/docket/10-RC-289571_Decision_and_Direction_of_Election_1c9bbf77.pdf | 309923 | `814424025b1044067e8880db41462f0566cecf14428ef251023b6ae3d92c74f5` |
| data/raw/nlrb_petitions/docket/10-RC-293160_Signed_RC_Petition_08a9f773.pdf | 266894 | `79d6d2c1c6250a6a94691a218e1876308e1b45e9c1b375cafa427f6acf4b1cca` |
| data/raw/nlrb_petitions/docket/10-RC-293398_Signed_RC_Petition_ad94c162.pdf | 248816 | `6232663e0ceae731af9e625fb172eb1dd98cd4e8377191d2a013461bfa9ff5c0` |
| data/raw/nlrb_petitions/docket/10-RC-294065_Signed_RC_Petition_bd762136.pdf | 425391 | `a74fc0547b20590eeec84de752d28e71d3c5ab3add98014cf04e4d33163a2b25` |
| data/raw/nlrb_petitions/docket/10-RC-294066_Signed_RC_Petition_efe00d60.pdf | 425478 | `f667adbd48c34e43017ecb914168b42ae059b541ec177ebc6b193c27adefba5a` |
| data/raw/nlrb_petitions/docket/10-RC-294094_Signed_RC_Petition_a5315efc.pdf | 290790 | `af43b4ba2af6c7f816b80b7443968d7656e3153e9545732049ce0cccd2822a40` |
| data/raw/nlrb_petitions/docket/10-RC-294270_Decision_and_Direction_of_Election_bb568cc4.pdf | 173447 | `deb8a1ff2a91fea77c2cddb6e4691e103dabaf1e38540b83b610ef805d74efc2` |
| data/raw/nlrb_petitions/docket/10-RC-294624_Signed_RC_Petition_c8c0e712.pdf | 415112 | `9ad81d0ec640d1f29a1bff25f67ac6c87936099017912f8d3d338346b7e2430d` |
| data/raw/nlrb_petitions/docket/10-RC-294680_Signed_RC_Petition_f5a7ae15.pdf | 424362 | `b9aac1373257a7831dd39f5530150814cfc3fbca3aa51790a400bf5c53ad7810` |
| data/raw/nlrb_petitions/docket/10-RC-294986_Signed_RC_Petition_5ca1c316.pdf | 425576 | `22d7121f2bce12427293d6d1efe5ed7f23972533330ce6240e613439ad4b8fcc` |
| data/raw/nlrb_petitions/docket/10-RC-295503_Signed_RC_Petition_ee4f366e.pdf | 423532 | `f2b04b62a6a44b6c9ee63f9c7577b4451e980b8dd798a5e14a5f3c6f33fa8c6c` |
| data/raw/nlrb_petitions/docket/10-RC-296248_Decision_and_Direction_of_Election_5c26ea73.pdf | 352207 | `cc9d9d7d11cc46eff178add4e6bb887595301f087825096a21a8674d250c2268` |
| data/raw/nlrb_petitions/docket/10-RC-296802_Signed_RC_Petition_5ff9aa83.pdf | 353804 | `76ffed0496d5656ece1e5e5925d2ea322ecface414a8bffb4b009570ed65c8db` |
| data/raw/nlrb_petitions/docket/10-RC-297006_Decision_and_Direction_of_Election_0defd0d8.pdf | 415057 | `221c467b5cd1448c4f4ea47c09aa93cea0273d7154fb48e25190ee00160bd7fd` |
| data/raw/nlrb_petitions/docket/10-RC-297006_Signed_RC_Petition_383cbc98.pdf | 261563 | `b78176b2d3415c1f89f475a6d76e07ab8dc46a546b0eeb2b8458964880308406` |
| data/raw/nlrb_petitions/docket/10-RC-298562_Decision_and_Direction_of_Election_5ac46290.pdf | 324785 | `2129f1ef2a2c8cc507bbb0e8b9ee47b1e2e1c1c7768bd4d4e1396c875faa2e64` |
| data/raw/nlrb_petitions/docket/10-RC-303601_Decision_and_Direction_of_Election_f8ddbb30.pdf | 276646 | `3a157e6b2582581ba60281261e3232b03307d05b65040e6e43833908b7c4fc98` |
| data/raw/nlrb_petitions/docket/10-RC-304076_Decision_and_Direction_of_Election_d56dc310.pdf | 170269 | `8812b25a0b5ce5e6216179eca47a551416c9c34ebda79464cd5d4dbfb63de092` |
| data/raw/nlrb_petitions/docket/10-RC-304155_Decision_and_Direction_of_Election_59f9c7aa.pdf | 283053 | `ab71c13724380f2d34169a7b0257ae97059a9300e172c0340c6781dbcba1d3d8` |
| data/raw/nlrb_petitions/docket/10-RC-307050_Signed_RC_Petition_de8478b2.pdf | 308297 | `f96e4646079170b5163c097671c70062989a91387f981ec98b3d530c7b413c3b` |
| data/raw/nlrb_petitions/docket/10-RC-308188_Decision_and_Direction_of_Election_59b47b5b.pdf | 227162 | `19e9ac8aa0cd04e923c205a9b6df2acd4e433f9038254f68cc03cf13ae4e67f8` |
| data/raw/nlrb_petitions/docket/10-RC-310377_Decision_and_Direction_of_Election_fdc17bd3.pdf | 182319 | `588cd4d43282850982568c6be048fba2f0a620536a634ee60d752cd9406f540a` |
| data/raw/nlrb_petitions/docket/10-RC-312421_Signed_RC_Petition_c6856f2b.pdf | 242803 | `d4b2d870d8157ae106ec2cc366c423e1d75b0c486bc67939c5592e87a5d52ab2` |
| data/raw/nlrb_petitions/docket/10-RC-313298_Decision_and_Direction_of_Election_bd287f38.pdf | 144297 | `9ce16d672ac72404b6fbe186317aaf31499feadcc88963874f63e7c2db256be2` |
| data/raw/nlrb_petitions/docket/10-RC-313298_Signed_RC_Petition_3ef59a76.pdf | 261746 | `4abc39e827d5f93581a1311b9174480b060e80ffdcc878a1267ecbd3c5f1b29f` |
| data/raw/nlrb_petitions/docket/10-RC-313666_Signed_RC_Petition_ad4fc54e.pdf | 248423 | `f1c786326a93924685f256c327e0c6404e0c552ef616e2f6a20520fe8ea0ba0e` |
| data/raw/nlrb_petitions/docket/10-RC-314646_Decision_and_Direction_of_Election_a7963b2b.pdf | 188953 | `45974ff496813d9fbcf8a14284924dd92654fef678ce0284580fad1cfb60c90d` |
| data/raw/nlrb_petitions/docket/10-RC-314706_Decision_and_Direction_of_Election_9677f952.pdf | 267180 | `dbf1c475464e6d0011dc6238d74bcced4355c295ec9177c06d6d4a4c33019940` |
| data/raw/nlrb_petitions/docket/10-RC-321858_Signed_RC_Petition_c1246448.pdf | 427091 | `2f2f7665139c89fb0765b66078cf3198efae20e597f728e3f23fae3bf21d38b8` |
| data/raw/nlrb_petitions/docket/10-RC-323431_Signed_RC_Petition_9a7dd06d.pdf | 430247 | `81f10a13f67d0d1c8843fa8246eeb1a828ca3bd3edce32397ddb898a3a582cce` |
| data/raw/nlrb_petitions/docket/10-RC-325112_Signed_RC_Petition_47b3cb39.pdf | 427725 | `8f15834210322530ded8ab60bb68c192fee5ba1e0751e2871167d981bcc71a68` |
| data/raw/nlrb_petitions/docket/10-RC-327683_Signed_RC_Petition_0a3be524.pdf | 336938 | `1d5425a97db2bcb6b61155957c71e1eee4ff2ba1a72cb60bce957533283524e1` |
| data/raw/nlrb_petitions/docket/10-RC-328253_Decision_and_Direction_of_Election_901fab7f.pdf | 373997 | `1edba9e18ac0982a2b60e73013254bec1c61fe6325581cf6c73c1d9378bec6b4` |
| data/raw/nlrb_petitions/docket/10-RC-329075_Signed_RC_Petition_6e0854d9.pdf | 254194 | `5df0f89794c2ac0cc22ddda373cc68dafa32f4bc51754b68997451a41dfebdab` |
| data/raw/nlrb_petitions/docket/10-RC-331585_Decision_and_Direction_of_Election_85d4761e.pdf | 141105 | `8596cec3b7f20bc4ccbd9175fcab2a0c56c1b23665f40fc56c0c32360e17ab26` |
| data/raw/nlrb_petitions/docket/10-RC-338023_Signed_RC_Petition_cba3eb09.pdf | 200843 | `82a364c8e7d5e371af8fd6fc6995c8f2b1199777cff87ed9b06a6a55b7eacc9f` |
| data/raw/nlrb_petitions/docket/10-RC-343613_Signed_RC_Petition_fdb4f88f.pdf | 250131 | `996c27aa93ec448654a622eb7310a6714463938838509985899219b64d27ea7b` |
| data/raw/nlrb_petitions/docket/10-RC-345530_Signed_RC_Petition_4ec1651b.pdf | 858246 | `4d66ba41ac8100ad7ebf082e1234addd7ba269f99200aaa23d1b46046bdc8b13` |
| data/raw/nlrb_petitions/docket/10-RC-345560_Signed_RC_Petition_231885ac.pdf | 251530 | `1fa16cde9d5bd5b15e7267452af1444193ba31dcae0c9b58adfbb72958a95b35` |
| data/raw/nlrb_petitions/docket/10-RC-349904_Signed_RC_Petition_44d3866f.pdf | 255283 | `d04031a7fe81b95ada55f5bcc63701ec90acce32a698fa6b6faede43939221f0` |
| data/raw/nlrb_petitions/docket/10-RC-350274_Signed_RC_Petition_776c62d5.pdf | 257289 | `6187e58b852933aff0c455554e32486922dff9072693f6a01b1ffc032865cb65` |
| data/raw/nlrb_petitions/docket/10-RC-350539_Decision_and_Direction_of_Election_c24c6321.pdf | 201831 | `62c7337c6ecebd1d21969ca3ef0cc2820b06f31332a3799ba1e4508f5288cac8` |
| data/raw/nlrb_petitions/docket/10-RC-351666_Signed_RC_Petition_c448b6e9.pdf | 250773 | `91046de1ed0fad99585c6d0725e33739f1712ffddcbb907c387eb9c22c9f6757` |
| data/raw/nlrb_petitions/docket/10-RC-353839_Signed_RC_Petition_f8b09e27.pdf | 249977 | `4ee5bd5ad745d5695edbb49635f5ed0fc69cc0b63cf9c0848e0c0e58128c96fd` |
| data/raw/nlrb_petitions/docket/10-RC-354969_Signed_RC_Petition_3e3ee8af.pdf | 249740 | `ef232b5336fabaf75991c47f2e4ad106f7c4fa83a14a66d3de66fe6254da94e4` |
| data/raw/nlrb_petitions/docket/10-RC-356045_Signed_RC_Petition_e1919f05.pdf | 251387 | `d9b3ebf8baee53b1c0acc0eb1f4395f0cbae3c8a1542d9348682c5d72f41fce8` |
| data/raw/nlrb_petitions/docket/10-RC-356054_Signed_RC_Petition_672a2429.pdf | 250727 | `ef3fa021deca9fe25b8403ca1846744cb3f03e1a26a103dc14cc7ba95d0a1860` |
| data/raw/nlrb_petitions/docket/10-RC-357236_Signed_RC_Petition_34a9e6bf.pdf | 1771010 | `566ad700a55fa41ed94e5619e820c9a8664daa92066325e904e9d4c8b2a2311c` |
| data/raw/nlrb_petitions/docket/10-RC-360363_Signed_RC_Petition_5d3a019a.pdf | 1025110 | `66f368c0688bb5813803abfb68c4bfa77068c0d7544b16cf55183b07f741c7d1` |
| data/raw/nlrb_petitions/docket/10-RC-360366_Signed_RC_Petition_6d1734b2.pdf | 853741 | `e052661c0dbfa94e6ce44935dd0fc80ae52953cd0d1f0e80132173c254fe41f3` |
| data/raw/nlrb_petitions/docket/10-RC-362891_Signed_RC_Petition_d25439da.pdf | 784272 | `e43b563695b91c7e91c243625092352fe32e415297b61dbcba0c9eb8f579b770` |
| data/raw/nlrb_petitions/docket/10-RC-363374_Signed_RC_Petition_d79421b1.pdf | 1606624 | `685e17066a71bdf6e492426dcfc98f789a86a261863613e96e0909fa1e2606cb` |
| data/raw/nlrb_petitions/docket/10-RC-365406_Signed_RC_Petition_0f6d884c.pdf | 440915 | `498330096a20f49167bb1bce16b376dddfb301d1f56385c3c1c7892afcf62686` |
| data/raw/nlrb_petitions/docket/10-RC-366331_Signed_RC_Petition_dd370aef.pdf | 411366 | `9f7347b57751d7506891b2387dd4b2491fc7acaccd05651333f2418e0071780e` |
| data/raw/nlrb_petitions/docket/10-RC-368383_Decision_and_Direction_of_Election_5922bee6.pdf | 584339 | `134dd1869a601dc70cb42429ed5b848b091f632c76d6c572c22ac53ae8dd2c9b` |
| data/raw/nlrb_petitions/docket/10-RC-369755_Signed_RC_Petition_a8c809cb.pdf | 1473479 | `6599875c20ace20b66ef59da85f12c6e505ef9ebffbabccd91e9dd9351e280cc` |
| data/raw/nlrb_petitions/docket/10-RC-369790_Signed_RC_Petition_fcbd6c95.pdf | 1455832 | `ec4036cf3681ab3400c5873a1be1d92c5819b8ae6630b5e6e65c2fcda5b4b222` |
| data/raw/nlrb_petitions/docket/10-RC-370845_Signed_RC_Petition_9e9fbdee.pdf | 177201 | `a33114483bb60b4a68e6df5fa6d218e5e88b955edd9db75f0f48e4c0515b4223` |
| data/raw/nlrb_petitions/docket/10-RM-160412_Decision_and_Direction_of_Election_3632c585.pdf | 151913 | `0615b165ade2d0bab5aa78160e4e41c378ae229e9f7933cfcda9a3636c7ded10` |
| data/raw/nlrb_petitions/docket/10-RM-160567_Decision_and_Direction_of_Election_08888253.pdf | 134416 | `3911472a9cd6bd1e6bb0415466cd7b3341287b8850ffc3908b338ee4644883d2` |
| data/raw/nlrb_petitions/docket/10-RM-328588_Signed_RM_Petition_cb1b4d18.pdf | 217243 | `3691ee7686c92ebf9eebc09a1fed9e57e05298d8ebc710a188f537191ae31c48` |
| data/raw/nlrb_petitions/docket/10-RM-329695_Signed_RM_Petition_048840fd.pdf | 216785 | `1e0daaa97ae1eda7aad4c57db4e178eb0a874c41a2374301796a8b94edca9495` |
| data/raw/nlrb_petitions/docket/12-RC-192284_Decision_and_Direction_of_Election_ad9bf616.pdf | 314758 | `a2f859d10d31cfe4713dfd4945b75e4fcbfbb5811e8e8dd0ccc163817b3c2140` |
| data/raw/nlrb_petitions/docket/12-RC-221465_Decision_and_Direction_of_Election_52cb8bdd.pdf | 133502 | `205cb99c3d4e1df8e3d02d9f75038357f8e19a292b5bbcb96968f53e672b3548` |
| data/raw/nlrb_petitions/docket/12-RC-221465_Decision_and_Direction_of_Election_e5d76934.pdf | 1091118 | `b33d47900ec32fe245b0070214cdb5ccdef094b30ac1cbec713614911201cf62` |
| data/raw/nlrb_petitions/docket/12-RC-316652_Signed_Amended_RC_Petition_53555d30.pdf | 425259 | `e65285350c786c72ec2754bf7d9e3baf86c3ac9dd53ef7e80ea2e6d477aa69a7` |
| data/raw/nlrb_petitions/docket/12-RC-316652_Signed_RC_Petition_d33557e4.pdf | 423782 | `07752fc8f6877967b13262b0f33824756564d223ac9e3378baa304a2f4ef05f7` |
| data/raw/nlrb_petitions/docket/15-RC-165961_Decision_and_Direction_of_Election_16a288a8.pdf | 39274 | `3ee0c1baa5c4d51d1d9885514222c3c028945b152d8652fc4d4ece63dccc98ce` |
| data/raw/nlrb_petitions/docket/15-RC-165961_Decision_and_Direction_of_Election_7819006e.pdf | 914568 | `f18b1237a8677f8b30b81e41c15bdffb4768ac00090f05b10ca880b3485e08e6` |
| data/raw/nlrb_petitions/docket/15-RC-222585_Decision_and_Direction_of_Election_c965d796.pdf | 851081 | `83cd21c498e3d2b55d6716c2c1e2a3b4091b5d3b04e4f1023fd4a0057f97b76c` |
| data/raw/nlrb_petitions/docket/15-RC-250213_Decision_and_Direction_of_Election_e5b412c2.pdf | 288821 | `43802fa17803f4d41eaa7d58de77cd989c6f31cfbc4fa92455a9b4519bdf2aeb` |
| data/raw/nlrb_petitions/docket/15-RC-262845_Decision_and_Direction_of_Election_e967d441.pdf | 176373 | `49f51f99a04e4aae8fb3a7da627c17fa7daa9836a6ff88630128ca69ef77e284` |
| data/raw/nlrb_petitions/docket/15-RC-265044_Decision_and_Direction_of_Election_af4e9a0f.pdf | 107879 | `4bb1255a139bcfb0132fd442ec7cb053dedc6993d7eecf090b04af1a1e72aeba` |
| data/raw/nlrb_petitions/docket/15-RC-289150_Decision_and_Direction_of_Election_c9febf8b.pdf | 908632 | `cd2a643b7b7c7609ceff062780d3afae4054bf485bd150ba47e1b452bd73445f` |
| data/raw/nlrb_petitions/monthly/region_10_petitions_november_2018_final_8aaa0f57.pdf | 1613024 | `cff6a39aa47c99c445cd7aa951c47b27a41aff4c881da31ff837b556809c40d0` |
| data/raw/nlrb_petitions/monthly/region_10_petitions_october_2018_final_0b6cd586.pdf | 2368344 | `8e86d62392d38e37d3011c43de241063a71efdd84c3c460d1ca33d04256fc40d` |
| data/raw/nlrb_petitions/monthly/region_10_petitions_september_2018_final_f6d0ba51.pdf | 1585244 | `87c615c564fce13b815dae554863273a99c11080a74b0208cddfd2d48fc9a00d` |
| data/raw/nlrb_petitions/monthly_urls.csv | 5961 | `b78fc346f70201312cbbb3bfe571c61a6a54204240ee7a53347034b7a1fa5ce9` |
| data/raw/osha/2016_ITA_Data_CY_2016.zip | 12106381 | `9f41c720fb02f78788f1090e5fc885fdb09343fc349c4ae4c80cc9165d83742f` |
| data/raw/osha/2017_ITA_Data_CY_2017.zip | 14682864 | `354fb246be90d6bac3d4a7c94e44f90d40f1d3ff73f911d37691ae98a87de0fb` |
| data/raw/osha/2018_ITA_Data_CY_2018.zip | 16970794 | `0bd2e8475a5766baba8883a1258a92168c43c5ff551c853b1992641814b4dc2f` |
| data/raw/osha/2019_ITA_Data_CY_2019.zip | 18898257 | `bf93ea7312bfe34d903c1272f15c785a61b8c8bbc6df6e09f0d3fe372205ac6e` |
| data/raw/osha/2020_ITA-Data-CY-2020.zip | 19480392 | `eb704f2cc343adc7710b48204015ac11c3018fae684f44747158d731e713899b` |
| data/raw/osha/2021_ITA-data-cy2021.zip | 19431073 | `5a11abc7c085f07f08f130c25bf78c85581b2379fb8b514f728bfcdf5d61b4a3` |
| data/raw/osha/2022_ITA-data-cy2022.zip | 19730409 | `e396af8038d40d74b96ebb6ee9b561bbcb8907ee66adff089402a676c919e6ef` |
| data/raw/osha/2023_ITA_300A_Summary_Data_2023_through_12-31-2024.zip | 24143043 | `25da8bc426db219a7a5fe872e73830afebdfac87c460f8cf6561658e7103b487` |
| data/raw/osha/2024_ITA_300A_Summary_Data_2024_through_12-31-2025.zip | 23855931 | `4cbce7ea32dd4060f442a528670936e552d1b731925f320d9d25a168f9b60b1d` |
| data/raw/osha/2025_ITA_300A_Summary_Data_2025_through_08-31-2026.csv | 88383913 | `9ea2ee5d7265cddf753d22633af17d4aaba4ab81629341462a8c9912d19a99fc` |
| data/raw/qcew/2013_qtrly_by_industry.zip | 470478873 | `636c5d6796d488aba9896b973294fa2319127ec4762cb2f4540b23b6347fa3d7` |
| data/raw/qcew/2014_qtrly_by_industry.zip | 473951053 | `28a5820f2ef5a85b1fd7323923a9fd724e4cd9dd543c8ca877fa8495b23b77e5` |
| data/raw/qcew/2015_qtrly_by_industry.zip | 476215406 | `30fa5f58be7e50d14f9c63a06ddeb131722ad88fe1ef0c43bd06934ced96df2f` |
| data/raw/qcew/2016_qtrly_by_industry.zip | 478579332 | `5e7bb105bb753c8758b67f7597108bc0c3e533c081477ba8013b47b4eeff319e` |
| data/raw/qcew/2017_qtrly_by_industry.zip | 460476363 | `15795392040cb4ad772c02e86f9a223dac742c61994570f07fda0d022375227c` |
| data/raw/qcew/2018_qtrly_by_industry.zip | 479980032 | `737c0c35a7eb66360541aad69ff8cdeac41569e50883ebd138db12523d8f2a0e` |
| data/raw/qcew/2019_qtrly_by_industry.zip | 481933888 | `5f0bc70a33085e0ef4068b6754a81576fab11cfb98ac1594e9b11bcfd9d1cabf` |
| data/raw/qcew/2020_qtrly_by_industry.zip | 473307134 | `95bdba370c843c2ca9c2210ab809e4a7be78896173ba8ab3c1edc080bc744919` |
| data/raw/qcew/2021_qtrly_by_industry.zip | 493754510 | `03e9e1133bd1f1ff2e80d030c73004b7d7f68a6a07446da08baad5f369f641e9` |
| data/raw/qcew/2022_qtrly_by_industry.zip | 470179743 | `872fa1f02b6d9ea5cd095da20664b0ee905f50d46e9a57cabda46915275e0488` |
| data/raw/qcew/2023_qtrly_by_industry.zip | 520099835 | `e265e892c36bfbdceb321e768afbbaa7b79c073db5ee35ed8c24ca15283fc1bd` |
| data/raw/qcew/2024_qtrly_by_industry.zip | 485093086 | `1b28a346a29adf06a3845641fdc131bdd5a85026a164a98038ebc6371a5e5bdf` |
| data/raw/qcew/2025_qtrly_by_industry.zip | 461142020 | `de4e522ed7ae7d46dcf6ce3fdd8447a948ebc7350debdc51afe39c8cac7258c9` |

## Feasibility outputs

| path | sha256 |
|---|---|
| outputs/feasibility/desc_cells.csv | `fdecfcd07c9ad0dfcf82c3907f74221bed884f558ba22802e87e7d17841454d0` |
| outputs/feasibility/desc_events_by_state_group.csv | `8265f740dde6b9c9db3939d03ac1e4b6b1fae9e458c71c830f597a69d96529d8` |
| outputs/feasibility/desc_events_by_year_role.csv | `fef1d1d6688aa9a7744dee54ea436fa9e9fa3e9133f48c1604b668b601aebc92` |
| outputs/feasibility/desc_rc_coding_funnel.csv | `910f4df7fcca51fae95ad42652abd9d4dcd5bcc11c117de9f03c17ba4ea8f203` |
| outputs/feasibility/desc_x_distribution.csv | `08ccd6caa7eefed4fd3f00a67d85c5733b9a4f16a361689a39b90b2d1a2ea389` |
| outputs/feasibility/desc_x_missing_by_group.csv | `f9d7a245073820258b79b2ccd74fcced04bd4cb8b04e939001d6e728c08b0ed0` |
| outputs/feasibility/feasibility_checks.csv | `7723522f14a2d5dd8be6656643cdcecd8456311cfc2672ba10141f25f043d656` |
| outputs/feasibility/feasibility_report.md | `36c7cf53b221705bb8b67917b17055e02097872bf262f43e0f0ac884bfef2383` |
| outputs/feasibility/simulation_draws.csv | `018ce6304db8a5fd08a09480c1ccc28747d9d5ccd9db95a44d77040533404bbf` |
