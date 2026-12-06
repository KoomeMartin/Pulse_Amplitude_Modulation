# Lab 4 — Interrogation Log

A record of the questions asked during this working session about **what is happening** in the PAM and FSK experiments and what the lab is asking, with a short answer and an honest status for each.

## About this log

- **Source:** reconstructed from the conversation. Questions are quoted or closely paraphrased, with spelling lightly cleaned. Nothing was added that was not asked.
- **Scope:** only the questions about understanding or checking. Requests to write, build or change something (the requirements, the design, the code, the LaTeX report, this log) are not listed.
- **Format follows the Lab 3 log** (`../Lab 3/interrogation.md`).
- **Status labels:**

| Label | Meaning |
|---|---|
| **Held up** | Later measurements or checks agree with the answer. |
| **Refined** | Mostly right, but later measurement changed or sharpened it. |
| **Corrected** | The answer was wrong or misleading and was fixed later. |
| **Theory only** | Standard signal-processing concepts, not tested on this lab's files. |

- Numbers quoted below come from `results/results.csv` (made by `run_experiments.py`). The write-up with the full tables is `latex/main.tex`. References like "Report §3.4" point to its sections.

---

## Q1. What do the PAM bandwidth questions mean, and is the "pulse" the signal?

**You asked:** to explain, "in depth and as clear as possible", the handout's question 1 on the 20 dB bandwidth (a: does pulse shape affect it, b: does pulse rate affect it, c: does 2- versus 4-level signalling affect it **if the data rate is constant**). You also asked whether it is about PAM, whether "the pulse" is "the signal", and for in-depth details on the scope.

**Short answer:**
- Yes, it is about PAM (Tab 1). FSK has its own questions later.
- The **pulse** is one small building-block shape (rectangle, triangle, half-sine) lasting at most one symbol period. The **signal** is a train of pulses, each scaled by the data: `s(t) = Σ a_k · p(t − kT)`.
- The **20 dB bandwidth** is how far out in frequency you must go before the power spectrum is 20 dB (100×) below its peak. Two readings: *outer* (last frequency still above −20 dB, including sidelobes) and *main-lobe* (stop at the first drop below −20 dB).
- Theory: for random zero-mean data the spectrum is `(power/T)·|P(f)|²`. Pulse and `T` set the shape. The number of levels only sets the height.
- **(a)** Shape matters strongly: at 1000 baud the outer bandwidth is 5320 Hz (50 % rectangle), 1460 Hz (triangle), 1275 Hz (half-sine). Sharp edges create large sidelobes.
- **(b)** Rate matters, in direct proportion (triangle: 710, 1460, 2950, 5888 Hz at 500, 1000, 2000, 4000 baud).
- **(c)** The trap: at the same *pulse* rate, 2- and 4-level give the same bandwidth. At the same *data* rate, 4-level needs half the pulses per second, so about half the bandwidth (triangle at 4000 bit/s: 5888 Hz against 2923 Hz). The cost is a level spacing one third as large (less noise margin).

**Status:** **Held up.** Measured, and the main-lobe numbers match the theory (for example 1804 Hz measured against 1810 Hz predicted for the 50 % rectangle). One caveat found along the way: the *outer* bandwidth of the rectangular pulse is irregular, because its sidelobes sit near −20 dB and the last crossing jumps between sidelobes. Use the main-lobe value for rectangles. Report §4.

---

## Q2. What does it mean to "affect" the 20 dB bandwidth? Gentle vs instantaneous FSK, and symbol rate?

**You asked:** (your wording "2obB" was read as 20 dB) what it means to affect the 20 dB bandwidth, and the handout's FSK questions: **5.** does gentle versus instantaneous frequency transition affect the 20 dB bandwidth, and **6.** does the symbol/bit rate affect it.

**Short answer:**
- "Affect" means: change one variable, keep everything else identical (same data, same seed), measure again, and see whether the number changes meaningfully.
- An FSK spectrum has two big peaks (about 4 and 8 kHz). The tones are 4 kHz apart, so the bandwidth can never be much below 4 kHz. The variables change the skirts around the tones.
- **Question 5:** an instantaneous switch is a sharp corner in time, so it spreads energy far out. A gentle switch is smooth. At the 20 dB level the difference is small. The large benefit appears further down (30, 40, 60 dB).
- **Question 6:** yes. A faster stream of symbols gives a wider bandwidth. The growth at 20 dB looks modest because the fixed 4 kHz tone spacing dominates the total.

**Status:** **Corrected, then refined.**
- **Corrected.** My first answer used results at 500 baud. At 500 and 1000 baud one symbol holds a whole number of cycles of both tones, so the "instantaneous" switch happens at zero crossings and is almost smooth. That made the comparison unrepresentative, and I reported "gentle is narrower by 2.7 %". I re-ran at 450 and 700 baud (and 150 to 2400 baud for question 6), where the switch is a real jump.
- **New result for question 5 (outer bandwidth):** at 20 dB the effect is small and inconsistent: within about 2 % at 450 baud (4496 to 4589 Hz), but gentle is 5 to 9 % *wider* at 700 baud (4931 to 5076 Hz against 4675 Hz), because a gentle sweep puts energy between the tones (about −15 dB). At 40 dB and 60 dB gentle is much narrower: at 450 baud, 60 dB, instantaneous never falls below the threshold before 24 kHz, while gentle 100 % stays within 6.8 kHz.
- **Question 6:** instantaneous 4232 to 4992 Hz over 150 to 1200 baud, gentle 4264 to 5590 Hz; roughly 4 kHz plus the bit rate. At 40 dB the growth is much larger (instantaneous 6.9 kHz to 17.1 kHz).
- **Not verified:** the cause of the odd instantaneous point at 2400 baud (4472 Hz outer, 54 Hz main lobe). It is excluded from the conclusions. My earlier explanation (whole cycles per symbol) applies at 2000 baud, not at 2400, so the cause there is unknown. The likely reason, a narrow line setting the 0 dB reference, was not tested.
- Report §5.

---

## Q3. Are we done with each point required?

**You asked:** whether every point required by the lab is done.

**Short answer:** the program covered every functional point in the handout (PAM 1 to 6, FSK 1 to 6, the spectrum analyzer tab). The written answers were *not* done: they had been explained in chat, but there was no write-up and no figure for FSK question 6. I also listed small items left out (sliders, eye diagram, bit-file sidecar) and the one unreliable data point.

**Status:** **Refined.** After this question the missing pieces were added: the FSK rate figure, the deeper-threshold data, two time-domain figures and the LaTeX report. Still not done: the report was not compiled here (no LaTeX on the machine), and the GUI was exercised by automated tests, not by hand.

---

## Summary of statuses

| Q | Topic | Status |
|---|---|---|
| 1 | PAM bandwidth questions, pulse vs signal | Held up |
| 2 | Meaning of "affect"; FSK gentle vs instantaneous; FSK rate | **Corrected**, then refined |
| 3 | Is everything required done? | Refined |

**Still open (not verified):**
- The cause of the instantaneous FSK result at 2400 baud.
- That the compiled PDF looks right (the LaTeX was written but not compiled here).
- Hand-testing of the GUI tabs (only automated tests were run).
- Whether other gentle-transition shapes (for example Gaussian) give the same trend.
