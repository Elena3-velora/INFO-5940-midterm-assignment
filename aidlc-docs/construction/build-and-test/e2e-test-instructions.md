# End-to-End Test Instructions

There is no automated browser test. No browser driver is installed; adding one was out of scope
(Unit 2 code summary). End-to-end testing is **manual**, by a person in a real browser:

1. Start both servers (README §5) and open `http://localhost:5173`.
2. Accept the privacy notice. On step 1, paste a sample resume from `backend/tests/eval/`
   (README §5, "Try it") or upload a text-based PDF or DOCX.
3. Go through all nine steps:
   - Correct one item on step 2 and check the contact details.
   - Paste `SAMPLE_JD` on step 3 and edit one requirement on step 4.
   - Check the statuses on step 5.
   - On step 6, answer one question, decline one, and skip one.
   - On step 7, accept, reject and edit suggestions.
   - Generate and edit a cover letter on step 8.
4. On step 9, download all six combinations: resume, letter, both × DOCX, PDF. Open each file.
5. Reload the browser in the middle of the wizard. It should return to the same step. Go back,
   change the resume, and check that later steps show the out-of-date banner.

**Status**: the team reported on 2026-12-17 that they did this through all nine steps and
downloaded all six export combinations with no errors (audit.md). Their report is the only
end-to-end browser evidence. The AI did not drive a browser.
