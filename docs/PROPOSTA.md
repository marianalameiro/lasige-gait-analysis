# Proposta de estágio — ritmos circadianos em registos de lares

Proposta escrita para o estágio no LASIGE (2026), transcrita do documento original na Drive.

When midnight becomes our afternoon: LLM for detection of circadian rhythms disruption in residential care records as an early marker of clinical deterioration and neurodegeneration 

Motivation
Every care home resident has a rhythm. They wake at roughly the same time, eat at the same times, sleep at the same times. The carers who look after them know this — not from a chart, but from years of observation. So when that rhythm starts to break, they notice. They write it down: "awake again at 3am," "slept through lunch for the third day," "very confused this evening, fine this morning," "wouldn't settle at all last night."
What they are describing, in plain language, is circadian disruption. And circadian disruption in older adults is not a minor inconvenience. It is one of the most reliable early signals of two distinct but related clinical problems: acute deterioration in the short term — infections, falls, delirium, hospitalisation — and neurodegeneration in the long term, where disrupted sleep architecture is now understood to be both a symptom and an accelerant of Alzheimer's disease and related dementias.
The problem is the same as it always is in residential care: the signal is there, written in the notes, and no one is reading it systematically. No one is tracking whether this resident's sleep has been gradually fragmenting over the past two weeks. No one is connecting Tuesday's restless night to Thursday's fall to the UTI diagnosed on Saturday.
This study asks whether a large language model can make those connections — reading daily care notes across rolling windows of time, detecting the pattern of circadian disruption as it builds, and flagging residents before the acute event or identifying those whose trajectory points toward cognitive decline. The model's output is structured as a clinical summary: something a carer can read in thirty seconds and a nurse can act on. But underneath that clinical utility is a deeper scientific question, and the one that motivates the longer arc of this research: the circadian rhythm is mathematically describable — a biological oscillator with known dynamics, measurable disruption, and clear EEG correlates in sleep spindles, slow-wave activity, and REM architecture. The words in a care note and the waves on an EEG may be telling the same story. This programme begins by establishing the linguistic signal. Phase 2 asks how it relates to the neural one.

Background & Approach
-What does relevant literature say?
Sleep disruption predicts acute illness and accelerates neurodegeneration. The glymphatic system clears amyloid-beta during slow-wave sleep — disrupt it, and Alzheimer's pathology builds faster. EEG captures this through spindle reduction, slow-wave deterioration, and REM architecture breakdown. LLMs can extract clinical patterns from nursing notes in hospitals. Caregivers in residential care document sleep changes daily in plain language.

-What are the gaps in the prior literature?
No one has applied LLMs to residential care text for sleep detection. No one has done temporally aggregated analysis across days rather than single notes. No one has validated this against both short-term clinical outcomes and long-term cognitive trajectories in the same cohort.

-How are you going to tackle those gaps?
Retrospective cohort. Rolling 7-day LLM analysis. Two outcome arms: acute events and cognitive decline. Validation against real outcomes, not annotators.

-What is your approach to the problem?
Five circadian disruption domains scored daily. 72-hour composite index. Output as structured handover summary. Blinded geriatric nurse as reference standard.

Results
-What do you hope to find?
That linguistic circadian disruption precedes both acute events and cognitive decline — early enough to intervene in one case and monitor in the other.

-What do you expect to find?
Gross sleep-wake reversal detects well. Subtle disruption detects poorly. The neurodegeneration arm will be noisier and slower — useful for Phase 2, not a clinical tool on its own.

Contribution
-How are your results going to contribute to scholarship?
First outcome-validated benchmark for LLM circadian detection in residential care. Methodological foundation for Phase 2 triangulating language with EEG sleep architecture.

-Why are your results going to matter to society?
Falls, delirium, and preventable hospitalisations are avoidable if caught early. Most people with dementia live in care homes. A passive surveillance tool built into existing handover workflows — requiring no additional clinical time — is scalable in a way nothing else currently is

(Speculative) abstract (150 words)
Sleep and circadian rhythm disruption in older adults is both a short-term predictor of acute clinical deterioration — falls, infections, delirium — and a long-term marker and driver of neurodegeneration, with established links to glymphatic dysfunction and the accumulation of Alzheimer's pathology. In residential care settings, this disruption is routinely observed and documented by caregivers in daily shift notes, but never systematically analysed. This study investigates whether large language models can detect the linguistic signature of circadian disruption across rolling windows of daily care records, flagging residents at risk of short-term adverse events and identifying those on trajectories toward cognitive decline. Using a retrospective cohort design with anonymised records from Portuguese residential facilities, we validate LLM output against both confirmed acute clinical outcomes and documented cognitive trajectories, evaluating sensitivity, specificity, and detection lead time. LLM output is structured as daily handover summaries, evaluated separately for clinical usability. This work constitutes Phase 1 of a programme aimed at triangulating linguistic circadian markers with EEG sleep architecture measures — directly addressing the relationship between the words carers write and the neural oscillator dynamics underneath them.

Methods

Timeline:

Developing a multidisciplinary framework for analyzing circadian rhythms disruption in patients with Parkinson’s 

Identified Gap: There is no direct evidence in the literature for the development of a multidisciplinary framework for analyzing circadian rhythms disruption. 

References: https://onlinelibrary.wiley.com/doi/pdfdirect/10.1111/ejn.15859?utm_source=consensus

https://www.e-jmd.org/upload/jmd-23216.pdf?utm_source=consensus

https://www.nature.com/articles/s41598-025-05580-2.pdf?utm_source=consensus

https://www.semanticscholar.org/paper/Neurological-Insights-into-Sleep-Disorders-in-Thangaleela-Sivamaruthi/8345f860b5ca2f9b5c4ecd725691cbabb05bc558?utm_source=consensus

https://www.mdpi.com/2079-7737/12/10/1294

Feasibility: All data required is available at UK Biobank. 

Data required: Core body temperature, neural activity, neuroimaging (PET/ MRI) of the SCN or brain regions, self reported sleep diaries, personal light exposure logs. High-throughput genomics data, large-scale health repository data and longitudinal actigraphy. 

Contribution: Novel perspective, a more accurate analysis

Extra: https://www.ukbiobank.ac.uk/about-our-data/

Early Roadmap: Extract accelerometer data (from UK Biobank), use bioinformatics algorithms to calculate some parameters and link that with the participant’s genetic, lifestyle and hospital records (all data is from UK Biobank).
Find genetic variants associated with specific actigraphy patterns, identifying clock genes that are modified. Analyse longitudinal data to find when circadian disruption begins before the onset of symptoms.
