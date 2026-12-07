# Trace 4 — Requêtes non-dérivables : `RequiresICU(P2)?` et `RequiresICU(P3)?`

> Simulation pédagogique d'aide à la décision aux urgences, sans usage médical réel.

- **Requête** : `RequiresICU(P2)?`
- **Verdict** : **NON PROUVÉ** — Espace Set-of-Support saturé sans clause vide
- **Étapes explorées** : 4

## Clauses initiales (FNC)

- `C1` : `Age(P1,72)` *(fait)*
- `C2` : `Age(P2,45)` *(fait)*
- `C3` : `Age(P3,30)` *(fait)*
- `C4` : `Available(D1)` *(fait)*
- `C5` : `Available(D2)` *(fait)*
- `C6` : `Available(E1)` *(fait)*
- `C7` : `Available(E2)` *(fait)*
- `C8` : `Available(ICU1)` *(fait)*
- `C9` : `Available(M1)` *(fait)*
- `C10` : `Available(N1)` *(fait)*
- `C11` : `Available(R1)` *(fait)*
- `C12` : `Bed(E1)` *(fait)*
- `C13` : `Bed(E2)` *(fait)*
- `C14` : `Bed(ICU1)` *(fait)*
- `C15` : `DL_Risk(P1,Critical,0.91)` *(fait)*
- `C16` : `Doctor(D1)` *(fait)*
- `C17` : `Doctor(D2)` *(fait)*
- `C18` : `Equipment(M1)` *(fait)*
- `C19` : `EquipmentType(M1,Monitor)` *(fait)*
- `C20` : `Fever(P1)` *(fait)*
- `C21` : `Fever(P2)` *(fait)*
- `C22` : `HasSymptom(P1,ChestPain)` *(fait)*
- `C23` : `HasSymptom(P1,ShortnessOfBreath)` *(fait)*
- `C24` : `HasSymptom(P2,Fever)` *(fait)*
- `C25` : `HasSymptom(P3,AbdominalPain)` *(fait)*
- `C26` : `HeartRate(P1,132)` *(fait)*
- `C27` : `HeartRate(P2,88)` *(fait)*
- `C28` : `HeartRate(P3,80)` *(fait)*
- `C29` : `LowBloodPressure(P1)` *(fait)*
- `C30` : `LowOxygen(P1)` *(fait)*
- `C31` : `ML_Risk(P1,High,0.87)` *(fait)*
- `C32` : `ML_Risk(P2,Low,0.8)` *(fait)*
- `C33` : `ML_Risk(P3,Low,0.8)` *(fait)*
- `C34` : `Nurse(N1)` *(fait)*
- `C35` : `OxygenSaturation(P1,87)` *(fait)*
- `C36` : `OxygenSaturation(P2,97)` *(fait)*
- `C37` : `OxygenSaturation(P3,98)` *(fait)*
- `C38` : `Patient(P1)` *(fait)*
- `C39` : `Patient(P2)` *(fait)*
- `C40` : `Patient(P3)` *(fait)*
- `C41` : `PatientWaiting(P1)` *(fait)*
- `C42` : `PatientWaiting(P2)` *(fait)*
- `C43` : `PatientWaiting(P3)` *(fait)*
- `C44` : `RespiratoryRate(P1,26)` *(fait)*
- `C45` : `RespiratoryRate(P2,16)` *(fait)*
- `C46` : `RespiratoryRate(P3,16)` *(fait)*
- `C47` : `Room(R1)` *(fait)*
- `C48` : `Specialty(D1,Cardiology)` *(fait)*
- `C49` : `Specialty(D2,General)` *(fait)*
- `C50` : `Tachycardia(P1)` *(fait)*
- `C51` : `Temperature(P1,39.0)` *(fait)*
- `C52` : `Temperature(P2,38.4)` *(fait)*
- `C53` : `Temperature(P3,36.8)` *(fait)*
- `C54` : `Type(E1,Emergency)` *(fait)*
- `C55` : `Type(E2,Emergency)` *(fait)*
- `C56` : `Type(ICU1,ICU)` *(fait)*
- `C57` : `¬HasSymptom(x_1,ChestPain) ∨ ¬LowBloodPressure(x_1) ∨ HighRisk(x_1)` *(R04)*
- `C58` : `¬LowOxygen(x_1) ∨ ¬Tachycardia(x_1) ∨ HighRisk(x_1)` *(R05)*
- `C59` : `¬Elderly(x_1) ∨ ¬Fever(x_1) ∨ ¬LowOxygen(x_1) ∨ HighRisk(x_1)` *(R06)*
- `C60` : `¬HasSymptom(x_1,ShortnessOfBreath) ∨ ¬Tachypnea(x_1) ∨ HighRisk(x_1)` *(R07)*
- `C61` : `¬HasSymptom(x_1,ChestPain) ∨ ¬HighBloodPressure(x_1) ∨ HighRisk(x_1)` *(R08)*
- `C62` : `¬LowBloodPressure(x_1) ∨ ¬SevereHypoxia(x_1) ∨ CriticalRisk(x_1)` *(R09)*
- `C63` : `¬HasSymptom(x_1,ChestPain) ∨ ¬LowOxygen(x_1) ∨ ¬Elderly(x_1) ∨ CriticalRisk(x_1)` *(R10)*
- `C64` : `¬HasSymptom(x_1,Confusion) ∨ ¬LowBloodPressure(x_1) ∨ CriticalRisk(x_1)` *(R11)*
- `C65` : `¬CriticalRisk(x_1) ∨ HighRisk(x_1)` *(R12)*
- `C66` : `¬Patient(x_1) ∨ ¬Fever(x_1) ∨ ModerateRisk(x_1)` *(R13)*
- `C67` : `¬HighRisk(x_1) ∨ RequiresUrgentEvaluation(x_1)` *(R14)*
- `C68` : `¬CriticalRisk(x_1) ∨ RequiresICU(x_1)` *(R15)*
- `C69` : `¬CriticalRisk(x_1) ∨ MonitoringRequired(x_1)` *(R16)*
- `C70` : `¬HighRisk(x_1) ∨ ¬HasSymptom(x_1,ChestPain) ∨ RequiresSpecialist(x_1,Cardiology)` *(R17)*
- `C71` : `¬HasSymptom(x_1,ShortnessOfBreath) ∨ ¬LowOxygen(x_1) ∨ RequiresSpecialist(x_1,Pulmonology)` *(R18)*
- `C72` : `¬Patient(x_1) ∨ ¬HasSymptom(x_1,AbdominalPain) ∨ RequiresSpecialist(x_1,General)` *(R19)*
- `C73` : `¬ModerateRisk(x_1) ∨ ¬Fever(x_1) ∨ RequiresSpecialist(x_1,General)` *(R20)*
- `C74` : `¬Patient(x_1) ∨ ¬HasSymptom(x_1,Confusion) ∨ RequiresSpecialist(x_1,Neurology)` *(R21)*
- `C75` : `¬HighRisk(x_1) ∨ RequiresEmergencyBed(x_1)` *(R22)*
- `C76` : `¬ModerateRisk(x_1) ∨ RequiresEmergencyBed(x_1)` *(R23)*
- `C77` : `¬PatientWaiting(x_1) ∨ RequiresExamRoom(x_1)` *(R24)*
- `C78` : `¬CriticalRisk(x_1) ∨ Priority(x_1,1)` *(R25)*
- `C79` : `¬MonitoringRequired(x_1) ∨ RequiresEquipment(x_1,Monitor)` *(R29)*
- `C80` : `¬Age(P1,72) ∨ Elderly(P1)` *(R01(inst))*
- `C81` : `¬RespiratoryRate(P1,26) ∨ Tachypnea(P1)` *(R02(inst))*
- `C82` : `¬OxygenSaturation(P1,87) ∨ SevereHypoxia(P1)` *(R03(inst))*
- `C83` : `¬RequiresICU(P2)` *(négation de la requête — SoS)*

## Trace d'exploration (aucune réfutation)

1. `Étape 1 [C84] : C83 + C68 sur (¬RequiresICU(P2) , RequiresICU(x_1_b68)) unif={x_1_b68/P2} => ¬CriticalRisk(P2)`
1. `Étape 2 [C85] : C84 + C62 sur (¬CriticalRisk(P2) , CriticalRisk(x_1_b144)) unif={x_1_b144/P2} => ¬LowBloodPressure(P2) ∨ ¬SevereHypoxia(P2)`
1. `Étape 3 [C86] : C84 + C63 sur (¬CriticalRisk(P2) , CriticalRisk(x_1_b145)) unif={x_1_b145/P2} => ¬HasSymptom(P2,ChestPain) ∨ ¬LowOxygen(P2) ∨ ¬Elderly(P2)`
1. `Étape 4 [C87] : C84 + C64 sur (¬CriticalRisk(P2) , CriticalRisk(x_1_b146)) unif={x_1_b146/P2} => ¬HasSymptom(P2,Confusion) ∨ ¬LowBloodPressure(P2)`

---

# Sous-trace : `RequiresICU(P3)?`

> Simulation pédagogique d'aide à la décision aux urgences, sans usage médical réel.

- **Requête** : `RequiresICU(P3)?`
- **Verdict** : **NON PROUVÉ** — Espace Set-of-Support saturé sans clause vide
- **Étapes explorées** : 4

## Clauses initiales (FNC)

- `C1` : `Age(P1,72)` *(fait)*
- `C2` : `Age(P2,45)` *(fait)*
- `C3` : `Age(P3,30)` *(fait)*
- `C4` : `Available(D1)` *(fait)*
- `C5` : `Available(D2)` *(fait)*
- `C6` : `Available(E1)` *(fait)*
- `C7` : `Available(E2)` *(fait)*
- `C8` : `Available(ICU1)` *(fait)*
- `C9` : `Available(M1)` *(fait)*
- `C10` : `Available(N1)` *(fait)*
- `C11` : `Available(R1)` *(fait)*
- `C12` : `Bed(E1)` *(fait)*
- `C13` : `Bed(E2)` *(fait)*
- `C14` : `Bed(ICU1)` *(fait)*
- `C15` : `DL_Risk(P1,Critical,0.91)` *(fait)*
- `C16` : `Doctor(D1)` *(fait)*
- `C17` : `Doctor(D2)` *(fait)*
- `C18` : `Equipment(M1)` *(fait)*
- `C19` : `EquipmentType(M1,Monitor)` *(fait)*
- `C20` : `Fever(P1)` *(fait)*
- `C21` : `Fever(P2)` *(fait)*
- `C22` : `HasSymptom(P1,ChestPain)` *(fait)*
- `C23` : `HasSymptom(P1,ShortnessOfBreath)` *(fait)*
- `C24` : `HasSymptom(P2,Fever)` *(fait)*
- `C25` : `HasSymptom(P3,AbdominalPain)` *(fait)*
- `C26` : `HeartRate(P1,132)` *(fait)*
- `C27` : `HeartRate(P2,88)` *(fait)*
- `C28` : `HeartRate(P3,80)` *(fait)*
- `C29` : `LowBloodPressure(P1)` *(fait)*
- `C30` : `LowOxygen(P1)` *(fait)*
- `C31` : `ML_Risk(P1,High,0.87)` *(fait)*
- `C32` : `ML_Risk(P2,Low,0.8)` *(fait)*
- `C33` : `ML_Risk(P3,Low,0.8)` *(fait)*
- `C34` : `Nurse(N1)` *(fait)*
- `C35` : `OxygenSaturation(P1,87)` *(fait)*
- `C36` : `OxygenSaturation(P2,97)` *(fait)*
- `C37` : `OxygenSaturation(P3,98)` *(fait)*
- `C38` : `Patient(P1)` *(fait)*
- `C39` : `Patient(P2)` *(fait)*
- `C40` : `Patient(P3)` *(fait)*
- `C41` : `PatientWaiting(P1)` *(fait)*
- `C42` : `PatientWaiting(P2)` *(fait)*
- `C43` : `PatientWaiting(P3)` *(fait)*
- `C44` : `RespiratoryRate(P1,26)` *(fait)*
- `C45` : `RespiratoryRate(P2,16)` *(fait)*
- `C46` : `RespiratoryRate(P3,16)` *(fait)*
- `C47` : `Room(R1)` *(fait)*
- `C48` : `Specialty(D1,Cardiology)` *(fait)*
- `C49` : `Specialty(D2,General)` *(fait)*
- `C50` : `Tachycardia(P1)` *(fait)*
- `C51` : `Temperature(P1,39.0)` *(fait)*
- `C52` : `Temperature(P2,38.4)` *(fait)*
- `C53` : `Temperature(P3,36.8)` *(fait)*
- `C54` : `Type(E1,Emergency)` *(fait)*
- `C55` : `Type(E2,Emergency)` *(fait)*
- `C56` : `Type(ICU1,ICU)` *(fait)*
- `C57` : `¬HasSymptom(x_1,ChestPain) ∨ ¬LowBloodPressure(x_1) ∨ HighRisk(x_1)` *(R04)*
- `C58` : `¬LowOxygen(x_1) ∨ ¬Tachycardia(x_1) ∨ HighRisk(x_1)` *(R05)*
- `C59` : `¬Elderly(x_1) ∨ ¬Fever(x_1) ∨ ¬LowOxygen(x_1) ∨ HighRisk(x_1)` *(R06)*
- `C60` : `¬HasSymptom(x_1,ShortnessOfBreath) ∨ ¬Tachypnea(x_1) ∨ HighRisk(x_1)` *(R07)*
- `C61` : `¬HasSymptom(x_1,ChestPain) ∨ ¬HighBloodPressure(x_1) ∨ HighRisk(x_1)` *(R08)*
- `C62` : `¬LowBloodPressure(x_1) ∨ ¬SevereHypoxia(x_1) ∨ CriticalRisk(x_1)` *(R09)*
- `C63` : `¬HasSymptom(x_1,ChestPain) ∨ ¬LowOxygen(x_1) ∨ ¬Elderly(x_1) ∨ CriticalRisk(x_1)` *(R10)*
- `C64` : `¬HasSymptom(x_1,Confusion) ∨ ¬LowBloodPressure(x_1) ∨ CriticalRisk(x_1)` *(R11)*
- `C65` : `¬CriticalRisk(x_1) ∨ HighRisk(x_1)` *(R12)*
- `C66` : `¬Patient(x_1) ∨ ¬Fever(x_1) ∨ ModerateRisk(x_1)` *(R13)*
- `C67` : `¬HighRisk(x_1) ∨ RequiresUrgentEvaluation(x_1)` *(R14)*
- `C68` : `¬CriticalRisk(x_1) ∨ RequiresICU(x_1)` *(R15)*
- `C69` : `¬CriticalRisk(x_1) ∨ MonitoringRequired(x_1)` *(R16)*
- `C70` : `¬HighRisk(x_1) ∨ ¬HasSymptom(x_1,ChestPain) ∨ RequiresSpecialist(x_1,Cardiology)` *(R17)*
- `C71` : `¬HasSymptom(x_1,ShortnessOfBreath) ∨ ¬LowOxygen(x_1) ∨ RequiresSpecialist(x_1,Pulmonology)` *(R18)*
- `C72` : `¬Patient(x_1) ∨ ¬HasSymptom(x_1,AbdominalPain) ∨ RequiresSpecialist(x_1,General)` *(R19)*
- `C73` : `¬ModerateRisk(x_1) ∨ ¬Fever(x_1) ∨ RequiresSpecialist(x_1,General)` *(R20)*
- `C74` : `¬Patient(x_1) ∨ ¬HasSymptom(x_1,Confusion) ∨ RequiresSpecialist(x_1,Neurology)` *(R21)*
- `C75` : `¬HighRisk(x_1) ∨ RequiresEmergencyBed(x_1)` *(R22)*
- `C76` : `¬ModerateRisk(x_1) ∨ RequiresEmergencyBed(x_1)` *(R23)*
- `C77` : `¬PatientWaiting(x_1) ∨ RequiresExamRoom(x_1)` *(R24)*
- `C78` : `¬CriticalRisk(x_1) ∨ Priority(x_1,1)` *(R25)*
- `C79` : `¬MonitoringRequired(x_1) ∨ RequiresEquipment(x_1,Monitor)` *(R29)*
- `C80` : `¬Age(P1,72) ∨ Elderly(P1)` *(R01(inst))*
- `C81` : `¬RespiratoryRate(P1,26) ∨ Tachypnea(P1)` *(R02(inst))*
- `C82` : `¬OxygenSaturation(P1,87) ∨ SevereHypoxia(P1)` *(R03(inst))*
- `C83` : `¬RequiresICU(P3)` *(négation de la requête — SoS)*

## Trace d'exploration (aucune réfutation)

1. `Étape 1 [C84] : C83 + C68 sur (¬RequiresICU(P3) , RequiresICU(x_1_b68)) unif={x_1_b68/P3} => ¬CriticalRisk(P3)`
1. `Étape 2 [C85] : C84 + C62 sur (¬CriticalRisk(P3) , CriticalRisk(x_1_b144)) unif={x_1_b144/P3} => ¬LowBloodPressure(P3) ∨ ¬SevereHypoxia(P3)`
1. `Étape 3 [C86] : C84 + C63 sur (¬CriticalRisk(P3) , CriticalRisk(x_1_b145)) unif={x_1_b145/P3} => ¬HasSymptom(P3,ChestPain) ∨ ¬LowOxygen(P3) ∨ ¬Elderly(P3)`
1. `Étape 4 [C87] : C84 + C64 sur (¬CriticalRisk(P3) , CriticalRisk(x_1_b146)) unif={x_1_b146/P3} => ¬HasSymptom(P3,Confusion) ∨ ¬LowBloodPressure(P3)`

## Commentaire pédagogique

Ni `P2` ni `P3` ne satisfont les prémisses de `CriticalRisk(x)`. L'espace *Set of Support* sature sans atteindre `□`, démontrant que l'USI n'est pas dérivable pour les patients stables.
