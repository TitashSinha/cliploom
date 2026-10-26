# Reference investigation

Investigated 2026-10-26.

## Sources and method

- Reference: https://www.choppity.com/tools/free-ai-clip-maker/
- REA: https://github.com/morluto/rea.git
- Inspected REA checkout commit: `b45a83368c11d02b9ed2acfeb04a19cac747b611`.
- Executed the official registry package `rea-agents@6.8.0`, using its local static JavaScript analyzer.
- Downloaded the public HTML, extracted inline script bodies into JavaScript files, and downloaded two scripts from the reference origin. No private account or private backend was inspected.
- Command: `npx --yes rea-agents@6.8.0 analyze-javascript-application B:/Claude/Projects/rea-captures/choppity --json`
- REA completed analysis of 12 selected artifacts. Evidence ID: `ev_7cf7c2e964a2dcd8f1ec7c106397beb09bd22a97bc84bc254f40f587e755a054`.
- Raw evidence is retained locally at `B:/Claude/Projects/rea-captures/choppity-analysis.json`; downloaded sources are outside this repository.
- Installed Node 24.15.0 produced an engine compatibility warning, but the analyzer returned successfully. A supported runtime should be used for repeated analysis.

## Observed presentation

Off-white background; bordered floating navigation; a two-column hero with explanation on the left and white input card on the right. Purple rounded primary actions, a URL field, dashed upload area, and a full-width Generate Clips button. Further sections explain workflow, captions, and reframing, followed by FAQs and related tools.

## Recovered behavior

The extracted `inline-12.js` handles file selection previews and removal, link previews, form validation, and submission. Its `runToolProcessing` function (starting at line 156) assigns `https://app.choppity.com/auth/register` as the default destination. For the `free-ai-clip-maker` slug it displays three progress strings on a 1,500 ms interval, then navigates after another 800 ms. This branch contains no media upload or clip-generation request. The form submit listener starts at line 280.

This supports a narrow conclusion: the inspected public page funnels users into registration. It does not reveal how authenticated clipping, transcription, ranking, or tracking work. Descriptions of those capabilities on the page are product claims, not reverse-engineered implementation evidence.

## Limits

REA performed static analysis, not runtime execution. Some dynamic relationships remain unresolved. REA reported inline scripts in page.html as unanalysed; those bodies were separately extracted into selected .js files, but extraction does not establish complete coverage. The clip-handler findings above were also checked directly in the extracted source. No claims are made about the authenticated app's behavior or private AI models.

## Independent implementation direction

Retain the useful upload-to-clips journey and generous layout. Use original Cliploom branding, a plum/coral palette, different typography and navigation, and a practical personal library. Implement actual processing independently. Avoid carrying over testimonials, usage counts, logos, or performance claims.
