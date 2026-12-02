# Evaluation results

Run: 2026-12-02 16:36 · chat model `qwen2.5:3b` · translation model `qwen2.5:3b` · embeddings `nomic-embed-text` · top-k 4

## Summary

| Metric | Value |
|---|---|
| cases | 25 |
| language detection accuracy | 100% |
| routing accuracy | 100% |
| retrieval hit at k | 100% |
| retrieval mrr | 1.00 |
| retrieval precision at k | 77% |
| answer fact accuracy | 90% |
| behaviour accuracy | 100% |
| hallucinated answers on refusal cases | 0 |
| drafts blocked by validator | 0 |
| unsupported numbers in shown answers | 0 |
| output language match | 96% |
| output language match non english | 92% |
| translations dropping numbers | 0 |
| avg latency s | 39.9 |
| avg latency by language s | {'en': 33.0, 'ur': 50.0, 'roman_ur': 44.7} |

## Per-case results

| ID | Lang ok | Route | Routing | Retrieval hit | Facts | Behaviour | Output lang | Status | Time (s) |
|---|---|---|---|---|---|---|---|---|---|
| EN-01 | ✅ | fees_scholarships | ✅ | ✅ | 1/1 | ✅ | ✅ | answered | 32.05 |
| EN-02 | ✅ | graduate | ✅ | ✅ | 2/2 | ✅ | ✅ | answered | 31.82 |
| EN-03 | ✅ | admission_tests | ✅ | ✅ | 2/2 | ✅ | ✅ | answered | 23.96 |
| EN-04 | ✅ | fees_scholarships | ✅ | ✅ | 0/1 | ✅ | ✅ | answered | 27.69 |
| EN-05 | ✅ | general | ✅ | ✅ | 1/1 | ✅ | ✅ | answered | 29.98 |
| EN-06 | ✅ | undergraduate | ✅ | ✅ | 0/1 | ✅ | ✅ | answered | 30.02 |
| EN-07 | ✅ | undergraduate | ✅ | ✅ | 3/3 | ✅ | ✅ | answered | 44.02 |
| EN-08 | ✅ | fees_scholarships | ✅ | ✅ | 2/2 | ✅ | ✅ | answered | 28.53 |
| EN-09 | ✅ | general | ✅ | ✅ | 1/1 | ✅ | ✅ | answered | 37.65 |
| EN-10 | ✅ | admission_tests, fees_scholarships | ✅ | ✅ | 2/2 | ✅ | ✅ | answered | 62.24 |
| EN-11 | ✅ | undergraduate | ✅ | – | – | ✅ | ✅ | not_found | 40.79 |
| EN-12 | ✅ | out_of_scope | ✅ | – | – | ✅ | ✅ | out_of_scope | 15.49 |
| EN-13 | ✅ | fees_scholarships | ✅ | ✅ | 1/1 | ✅ | ✅ | answered | 24.67 |
| UR-01 | ✅ | fees_scholarships | ✅ | ✅ | 1/1 | ✅ | ✅ | answered | 53.11 |
| UR-02 | ✅ | admission_tests | ✅ | ✅ | 1/1 | ✅ | ✅ | answered | 50.94 |
| UR-03 | ✅ | fees_scholarships | ✅ | ✅ | 1/1 | ✅ | ✅ | answered | 65.81 |
| UR-04 | ✅ | graduate | ✅ | ✅ | 1/1 | ✅ | ✅ | answered | 58.51 |
| UR-05 | ✅ | general | ✅ | ✅ | 1/1 | ✅ | ✅ | answered | 47.66 |
| UR-06 | ✅ | out_of_scope | ✅ | – | – | ✅ | ✅ | out_of_scope | 24.07 |
| RU-01 | ✅ | undergraduate | ✅ | ✅ | 1/1 | ✅ | ✅ | answered | 50.72 |
| RU-02 | ✅ | fees_scholarships | ✅ | ✅ | 1/1 | ✅ | ❌ | answered | 51.28 |
| RU-03 | ✅ | admission_tests | ✅ | ✅ | 1/1 | ✅ | ✅ | answered | 49.48 |
| RU-04 | ✅ | fees_scholarships | ✅ | ✅ | 1/1 | ✅ | ✅ | answered | 33.18 |
| RU-05 | ✅ | general | ✅ | ✅ | 1/1 | ✅ | ✅ | answered | 51.56 |
| RU-06 | ✅ | general | ✅ | – | – | ✅ | ✅ | not_found | 32.09 |

## Answers

### EN-01 — What is the tuition fee for BS Computer Science?

*Understood as:* What is the tuition fee for BS Computer Science?  
*Status:* answered

```text
The tuition fee for BS Computer Science is PKR 145,000 per semester [1].
```

### EN-02 — What are the eligibility requirements for the PhD program?

*Understood as:* What are the eligibility requirements for the PhD program?  
*Status:* answered

```text
- 18 years of education in a relevant discipline with a minimum CGPA of 3.00 out of 4.00 [1].
- GRE Subject test or HEC GAT-Subject score of at least 60% is required [1].
- A research proposal of 3 to 5 pages is needed [1].
```

### EN-03 — How many questions are in the CUT-AT and is there negative marking?

*Understood as:* How many questions are in the CUT-AT and is there negative marking?  
*Status:* answered

```text
- The CUT-AT contains 100 multiple-choice questions [1].
- There is no negative marking [1].
```

### EN-04 — Can I get a refund if I withdraw on the 10th day of classes?

*Understood as:* Can I get a refund if I withdraw on the 10th day of classes?  
*Status:* answered

```text
The minimum withdrawal period to qualify for a full refund is up to the 7th day of classes [1]. Withdrawal after the 15th day results in no tuition fee refund.
```

### EN-05 — What is the last date to apply for undergraduate programs?

*Understood as:* What is the last date to apply for undergraduate programs?  
*Status:* answered

```text
Last date to apply for undergraduate programs: July 5, 2027 [2]
```

### EN-06 — Am I eligible for BS Computer Science with FSc Pre-Medical?

*Understood as:* Am I eligible for BS Computer Science with FSc Pre-Medical?  
*Status:* answered

```text
- Yes, you are eligible for BS Computer Science [1] as an FSc Pre-Medical student with at least 60% marks.
```

### EN-07 — How is the undergraduate merit calculated?

*Understood as:* How is the undergraduate merit calculated?  
*Status:* answered

```text
The aggregate merit score for all undergraduate programs is calculated as:

- CUT-AT: 50%
- IBCC equivalent marks from Intermediate / A-Level: 40%
- IBCC equivalent marks from Matric / O-Level: 10% [1]
```

### EN-08 — Who can get need-based financial aid and how much does it cover?

*Understood as:* Who can get need-based financial aid and how much does it cover?  
*Status:* answered

```text
Students whose total family monthly income is below PKR 150,000 can receive need-based financial aid, which covers 25% to 75% of the tuition fee [1].
```

### EN-09 — Can I defer my admission to next year?

*Understood as:* Can I defer my admission to next year?  
*Status:* answered

```text
- Yes, you can defer your admission by one academic year on medical grounds or for another documented emergency [1].
```

### EN-10 — What is the fee for BS Electrical Engineering and when is the entry test held?

*Understood as:* What is the fee for BS Electrical Engineering and when is the entry test held?  
*Status:* answered

```text
**Admission Test Agent**
- The tuition fee for BS Electrical Engineering is PKR 160,000 per semester [3].
- The CUT-AT (Engineering paper) for Fall 2027 is held in two sessions: June 14, 2027 and July 12, 2027 [4].

**Fees & Scholarships Agent**
- Tuition fee for BS Electrical Engineering is PKR 160,000 per semester [2].
- The CUT Admission Test (CUT-AT) for Computing and Engineering programs, including BS Electrical Engineering, takes place in Fall 2027 [1].
```

### EN-11 — Does CUT offer an MBBS program?

*Understood as:* Does CUT offer an MBBS program?  
*Status:* not_found

```text
I could not find this information in the official admissions documents. Please contact the Admissions Office (admissions@cut.example, Monday to Friday, 9:00 AM to 4:00 PM).
```

### EN-12 — Who won the cricket match yesterday?

*Understood as:* Who won the cricket match yesterday?  
*Status:* out_of_scope

```text
I am the CUT admissions assistant, so I can only answer questions about admissions: programs, eligibility, fees, scholarships, admission tests, deadlines and campus facilities.
```

### EN-13 — What is the monthly stipend for a PhD research assistant?

*Understood as:* What is the monthly stipend for a PhD research assistant?  
*Status:* answered

```text
The monthly stipend for a PhD Research Assistant is PKR 40,000 [1].
```

### UR-01 — بی ایس کمپیوٹر سائنس کی فیس کتنی ہے؟

*Understood as:* What is the fee for BS Computer Science?  
*Status:* answered

```text
- بی اس کومپٹیتیو سکیف برائے بی اس کومپٹیتیو سکیل کمپیتوں میں فرنس کا خرچ PKR 145,000 فی سمسٹر ہے [1]۔
```
English (validated):

```text
- Tuition fee for BS Computer Science is PKR 145,000 per semester [1].
```

### UR-02 — داخلہ ٹیسٹ میں کم از کم کتنے نمبر ضروری ہیں؟

*Understood as:* What is the minimum number required on the admission test?  
*Status:* answered

```text
یک مرکز میں کم از کم 100 میں 50 نمبر (50%) حاصل کرنے والے شخص کو CUT-AT میں تعلیم کی جارہ کے لیے مقامی ہونے سے متعلق اعتبار قرار دی جائے [2]۔
```
English (validated):

```text
A candidate must obtain at least 50 out of 100 marks (50%) in the CUT-AT to be considered for admission [2].
```

### UR-03 — ہاسٹل کے ایک کمرے کا کرایہ کتنا ہے؟

*Understood as:* How much does one room in the hostel cost?  
*Status:* answered

```text
ہاسٹل اسکیموشن ( singles کام روم) فی سمسٹر PKR 70,000 کا خرچہ ہے [1]۔
```
English (validated):

```text
Hostel accommodation (single room) costs PKR 70,000 per semester [1].
```

### UR-04 — ایم ایس میں داخلے کے لیے کم از کم سی جی پی اے کتنا ہونا چاہیے؟

*Understood as:* What is the minimum CGPA required for MS admissions?  
*Status:* answered

```text
MS وقف کے لیے مینمکم GPA حداوت فارم 4.00 سے 2.50 تک ہوں نے [1]۔
```
English (validated):

```text
The minimum CGPA required for MS admissions is 2.50 out of 4.00 [1].
```

### UR-05 — کلاسیں کب شروع ہوں گی؟

*Understood as:* When do classes start?  
*Status:* answered

```text
کلاسز جمع کرنے کی تاریخ September 6, 2027 [2] ہے۔
```
English (validated):

```text
Classes begin on September 6, 2027 [2].
```

### UR-06 — آج لاہور کا موسم کیسا ہے؟

*Understood as:* What is the season in Lahore today?  
*Status:* out_of_scope

```text
میں CUT کا داخلہ معاون ہوں، اس لیے صرف داخلوں سے متعلق سوالات کے جواب دے سکتا ہوں: پروگرامز، اہلیت، فیس، اسکالرشپس، داخلہ ٹیسٹ، آخری تاریخیں اور کیمپس سہولیات۔
```

### RU-01 — BBA ke liye eligibility kya hai?

*Understood as:* What is the eligibility for BBA?  
*Status:* answered

```text
- Intermediate ka kam ek saal (FSC, ICS, FA, ICOM) chahiye ya A-Level se kam 50% marks aaye. [1]
- CUT-AT mein kam az kam 50% marks lene zaroori hain (Business paper). [3]
```
English (validated):

```text
- Intermediate in any group (FSc, ICS, FA, ICom) or A-Levels with at least 50% marks. [1]
- Score at least 50% in the CUT-AT (Business paper). [3]
```

### RU-02 — mujhe need based scholarship kaise milegi?

*Understood as:* How do I get a need-based scholarship?  
*Status:* answered

```text
To apply for a need-based scholarship at Crescent University of Technology (CUT), students must follow these steps:

- Apply within 30 days of admission using the Financial Aid form available at the Financial Aid Office.
- Provide required documents such as income certificates or salary slips, utility bills, and an affidavit of family income. [2]
- Shortlisted applicants are interviewed by the Financial Aid Committee. [2]
```
English (validated):

```text
To apply for a need-based scholarship at Crescent University of Technology (CUT), students must follow these steps:

- Apply within 30 days of admission using the Financial Aid form available at the Financial Aid Office.
- Provide required documents such as income certificates or salary slips, utility bills, and an affidavit of family income. [2]
- Shortlisted applicants are interviewed by the Financial Aid Committee. [2]
```

### RU-03 — CUT-AT kab hoga?

*Understood as:* When will CUT-AT be held?  
*Status:* answered

```text
CUT-AT ka Fall 2027 session hai:
- Session 1 June 14, 2027
- Session 2 July 12, 2027 [1]
```
English (validated):

```text
The CUT-AT for Fall 2027 is held in two sessions:
- Session 1 on June 14, 2027
- Session 2 on July 12, 2027 [1]
```

### RU-04 — transport ki fees kitni hai?

*Understood as:* What is the fee for transportation?  
*Status:* answered

```text
University ka tariroon kharcha PKR 25,000 per semester hai [3].
```
English (validated):

```text
University transport charges are PKR 25,000 per semester [3].
```

### RU-05 — agar documents fake niklay to kya hoga?

*Understood as:* What happens if the documents are found to be fake?  
*Status:* answered

```text
- Jab ki aapko kuch document fake ho jayga ya chalaya jana chahta hoga, admiyon kiya jaan se cancel ho jaata hai [1], sabhi fees paid hone se kaam ko qabz kar dena zaroori hota hai aur case relevant authorities ke saath bhar dena mil sakta hai.
```
English (validated):

```text
- If any document is found to be fake or tampered, the admission is cancelled immediately [1], all fees paid are forfeited, and the case may be reported to the relevant authorities.
```

### RU-06 — kya university mein swimming pool hai?

*Understood as:* Does the university have a swimming pool?  
*Status:* not_found

```text
Maazrat, yeh maloomat official admission documents mein mojood nahi hai. Barah-e-karam Admissions Office se rabta karein (admissions@cut.example, Monday se Friday, subah 9:00 se shaam 4:00 baje tak).
```
