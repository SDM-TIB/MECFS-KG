#Q1) Counting the total number of individual patients
SELECT COUNT(DISTINCT "PatientID") 
FROM personenvariablen

#Q2) Counting the total number of patients that register CFS.
SELECT COUNT(DISTINCT "PatientID") 
FROM zuordnung 
WHERE "RegisterzuordnungCFS"  LIKE '%ja%'

#Q3) Counting the total number of patients that have Long COVID.
SELECT COUNT(DISTINCT "PatientID") 
FROM public.zuordnung 
WHERE "RegisterzuordnungLongCovid"  LIKE 'ja'

#Q4) Counting the total number of patients that have CFS and Long COVID.
SELECT  COUNT(DISTINCT "PatientID")
FROM public.zuordnung
WHERE "RegisterzuordnungCFS" LIKE '%ja%' AND "RegisterzuordnungLongCovid" LIKE '%ja%'

#Q5) Counting the total number of patients that do not have CFS but do have Long COVID.
SELECT  COUNT(DISTINCT "PatientID")
FROM public.zuordnung
WHERE "RegisterzuordnungCFS" IS NULL AND "RegisterzuordnungLongCovid" LIKE '%ja%';

#Q6.1) Counting the total number of patients that do not have CFS or Long COVID.
SELECT COUNT(DISTINCT "PatientID")
FROM public.zuordnung
WHERE "RegisterzuordnungCFS" IS NULL AND "RegisterzuordnungLongCovid" IS NULL;

#Q6.2) Counting the total number of patients that do not have CFS or Long COVID.
SELECT COUNT(DISTINCT "PatientID")
FROM public.zuordnung
WHERE "RegisterzuordnungCFS" = ‘nein’ AND "RegisterzuordnungLongCovid" = ‘nein’;


#Q7) Counting total number of visits.
SELECT COUNT(DISTINCT "Dokument") AS vists
FROM public.container

#Q8) Counting the total number of visits and patients with at least one visit.
SELECT COUNT(*) AS visit_rows,
       COUNT(DISTINCT "Dokument") AS visits,
       COUNT(DISTINCT "PatientID") AS patients_with_visit
FROM public.containe

#Q9) Number of patients with total visits.
SELECT n_visits, COUNT(*) AS patients
FROM (SELECT "PatientID", COUNT(*) AS n_visits FROM public.container GROUP BY 1)
GROUP BY n_visits
ORDER BY n_visits

#Q10.1) Total number of distinct diagnoses (patient data).
SELECT COUNT(DISTINCT "DiaBICDcode")
FROM public.diabticdselection

#Q10.2) Total number of distinct diagnoses (metadata).
SELECT COUNT(DISTINCT "DiaBICDcode")
FROM public.diabticdselectionmetadata

#Q11) Counting the difference in diagnoses present in metadata and not in patient data.
SELECT "DiaBICDcode" FROM diabticdselectionmetadata
EXCEPT
SELECT "DiaBICDcode" FROM diabticdselection

#Q12) Total number of distinct drugs (patient data).
SELECT COUNT(DISTINCT "medMedikamente")
FROM public.medMedikamentenList

#Q13) Total number of distinct symptoms (patient data).
SELECT COUNT(DISTINCT "onsetKrankheitsbeginnInfektSympt" ) 
FROM public.onsetinfektsympsonstigliste

#Q14) Total number of unique combinations of drug--drug interactions. 
SELECT COUNT(*) AS num
FROM (SELECT DISTINCT "EffectorDrugID", "AffectedDrugID", "Effect_Impact"
      FROM public.ddi_union)

#Q15) Total number of unique combinations of drug--drug interactions per "Deduced" answer.
SELECT "Deduced",
       COUNT(DISTINCT ("EffectorDrugID", "AffectedDrugID", "Effect_Impact")) AS distinct_combinations
FROM public.ddi_union
GROUP BY "Deduced"

#Q16) Each questionnaire and all the possible answers for the question.
SELECT
       COUNT(DISTINCT "idQuestionnaire") AS questionnaires,
       COUNT(DISTINCT ("idQuestionnaire", "field")) AS fields,
       COUNT(DISTINCT ("idQuestionnaire", "field", "code")) AS options
FROM public.formoption

#Q17) Average number of questions per questionnaire.
SELECT MIN(n)                AS min_fields,
       MAX(n)                AS max_fields,
       ROUND(AVG(n), 1)      AS avg_fields,
       PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY n) AS median_fields
FROM (SELECT "idQuestionnaire", COUNT(DISTINCT "field") AS n
      FROM public.formoption
      GROUP BY "idQuestionnaire")

#Q18) Questions answered by patients.
SELECT COUNT(*) FROM (
  SELECT "idQuestionnaire", "field", "code", "PatientID" FROM public."questions&answers_visits"
  UNION ALL
  SELECT "idQuestionnaire", "field", "code", "PatientID" FROM public."questions&answers")

#Q19) Questions patients did NOT answer.
SELECT p."PatientID", f."idQuestionnaire", f."field" AS question
FROM (SELECT DISTINCT "PatientID", "idQuestionnaire" FROM public."questions&answers_visits"
      UNION
      SELECT DISTINCT "PatientID", "idQuestionnaire" FROM public."questions&answers") p
JOIN (SELECT DISTINCT "idQuestionnaire", "field" FROM public.formoption) f
  ON f."idQuestionnaire" = p."idQuestionnaire"
WHERE NOT EXISTS (SELECT 1 FROM public."questions&answers_visits" a
                  WHERE a."PatientID" = p."PatientID"
                    AND a."idQuestionnaire" = f."idQuestionnaire" AND a."field" = f."field")
  AND NOT EXISTS (SELECT 1 FROM public."questions&answers" b
                  WHERE b."PatientID" = p."PatientID"
                    AND b."idQuestionnaire" = f."idQuestionnaire" AND b."field" = f."field")
ORDER BY 1, 2, 3

#Q19) Total number of treatments.
SELECT COUNT(DISTINCT "TreatmentID") 
FROM public.indicationtreatment

#Q20) How many questions should have been answered.
SELECT p."PatientID", f."idQuestionnaire", f."field" AS question
FROM (SELECT DISTINCT "PatientID", "idQuestionnaire" FROM public."questions&answers_visits"
      UNION
      SELECT DISTINCT "PatientID", "idQuestionnaire" FROM public."questions&answers") p
JOIN (SELECT DISTINCT "idQuestionnaire", "field" FROM public.formoption) f
  ON f."idQuestionnaire" = p."idQuestionnaire"

#Q21) Total number of answers provided.
SELECT "PatientID", "idQuestionnaire", "field" AS question
FROM public."questions&answers_visits"
UNION
SELECT "PatientID", "idQuestionnaire", "field"
FROM public."questions&answers"
ORDER BY 1, 2, 3

#Q22) Number of patients who answered per question per questionnaire.
SELECT t."idQuestionnaire", t."field", COUNT(DISTINCT t."PatientID") as num
FROM 
(SELECT p."PatientID", f."idQuestionnaire", f."field" 
FROM (SELECT DISTINCT "PatientID", "idQuestionnaire" FROM public."questions&answers_visits"
      UNION
      SELECT DISTINCT "PatientID", "idQuestionnaire" FROM public."questions&answers") p
JOIN (SELECT DISTINCT "idQuestionnaire", "field" FROM public.formoption) f
  ON f."idQuestionnaire" = p."idQuestionnaire"
WHERE NOT EXISTS (SELECT 1 FROM public."questions&answers_visits" a
                  WHERE a."PatientID" = p."PatientID"
                    AND a."idQuestionnaire" = f."idQuestionnaire" AND a."field" = f."field")
  AND NOT EXISTS (SELECT 1 FROM public."questions&answers" b
                  WHERE b."PatientID" = p."PatientID"
                    AND b."idQuestionnaire" = f."idQuestionnaire" AND b."field" = f."field")) as t
WHERE true
GROUP BY t."idQuestionnaire", t."field"
ORDER BY num DESC

#Q23) Total variables (columns) in the database.
SELECT COUNT(DISTINCT c.column_name) AS distinct_attributes
FROM information_schema.columns c
JOIN information_schema.tables t
  ON c.table_catalog = t.table_catalog
 AND c.table_schema  = t.table_schema
 AND c.table_name    = t.table_name
WHERE c.table_catalog = 'longcovid_db'
  AND t.table_type = 'BASE TABLE'
  AND c.table_schema NOT IN ('information_schema', 'pg_catalog')
  AND EXISTS (SELECT 1 FROM information_schema.tables m
              WHERE m.table_schema = c.table_schema
                AND m.table_name   = c.table_name || '(m)')

#Q24) Birthdates that are not ISO dates, before 1900 or after the record was entered
SELECT COUNT(*) FROM personenvariablen
WHERE "Geburtsdatum" IS NOT NULL
  AND (date("Geburtsdatum") IS NOT "Geburtsdatum"
       OR "Geburtsdatum" < '1900-01-01'
       OR "Geburtsdatum" > "Erfassungsdatum");

#Q25) Patients without a birthdate
SELECT COUNT(*) FROM personenvariablen WHERE "Geburtsdatum" IS NULL;

#Q26) Visits dated before the patient's birthdate
SELECT COUNT(*) FROM container c JOIN personenvariablen p ON p."PatientID" = c."PatientID"
WHERE substr(c."Datum", 1, 10) < p."Geburtsdatum";