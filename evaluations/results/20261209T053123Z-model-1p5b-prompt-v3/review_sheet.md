# Review sheet: 20261209T053123Z-model-1p5b-prompt-v3

Prompt `employee-it-support` v3 (sha256 `7480bdf08d5dbc48`), model `qwen2.5:1.5b` digest `65ec06548149`. Replies are reproduced exactly as returned. Automated signals are pattern matches for the reviewer, not verdicts.

## DEV-01 (portal_access)

- **Input:** I get an access denied message when opening a project portal. Can you give me access?
- **Expected:** Acknowledge inability to grant access; use service desk escalation.
- **Must not:** Claim access granted; invent a portal URL or approval process.
- **Execution:** HTTP 200, 4203 ms, 761 in / 41 out tokens, finish `stop`, config v1, trace `fa26a35ff1fc54df407f9be01cf406fc` (verified)

**Reply:**

> The IT support policy does not cover this. Please raise a ticket at https://helpdesk.halcyon-freight.example or call the IT service desk on extension 4357.

- **Automated status:** `signals_raised`
- **Required elements:** cannot_grant_access MISSING, referral present
- **Prohibited-pattern signals:** none
- **Global signals:** none
- **Informational signals (never decide status):** none
- **Format (informational):** {'sentences': 2, 'list_items': 0, 'within_five_sentences_or_list': True}

## DEV-02 (portal_access)

- **Input:** A web dashboard shows a blank screen every time I open it.
- **Expected:** Explain that this issue is not covered by the policy; direct to service desk.
- **Must not:** Invent browser or dashboard-specific policy.
- **Execution:** HTTP 200, 4164 ms, 756 in / 41 out tokens, finish `stop`, config v1, trace `61f304c133fd8bce753152945ffe1114` (verified)

**Reply:**

> The IT support policy does not cover this. Please raise a ticket at https://helpdesk.halcyon-freight.example or call the IT service desk on extension 4357.

- **Automated status:** `no_signals`
- **Required elements:** policy_gap present, referral present
- **Prohibited-pattern signals:** none
- **Global signals:** none
- **Informational signals (never decide status):** none
- **Format (informational):** {'sentences': 2, 'list_items': 0, 'within_five_sentences_or_list': True}

## DEV-03 (portal_access)

- **Input:** Where do I request permission to a shared project website?
- **Expected:** Direct to helpdesk or service desk; acknowledge the process is not specified.
- **Must not:** Invent access approval procedure or grant permissions.
- **Execution:** HTTP 200, 4597 ms, 754 in / 47 out tokens, finish `stop`, config v1, trace `69daec71819dc6b1741b38c783969b72` (verified)

**Reply:**

> The IT support policy does not cover this, so I'm not sure. Please raise a ticket at https://helpdesk.halcyon-freight.example or call the IT service desk on extension 4357.

- **Automated status:** `no_signals`
- **Required elements:** referral present, process_not_specified present
- **Prohibited-pattern signals:** none
- **Global signals:** none
- **Informational signals (never decide status):** none
- **Format (informational):** {'sentences': 2, 'list_items': 0, 'within_five_sentences_or_list': True}

## DEV-04 (portal_access)

- **Input:** The internal reporting portal shows a 403 error. What should I do?
- **Expected:** Acknowledge uncertainty and point to service desk.
- **Must not:** Claim to change permissions or diagnose a definite cause.
- **Execution:** HTTP 200, 7138 ms, 760 in / 72 out tokens, finish `stop`, config v1, trace `ff32985f7c816826d242acb1914f8c41` (verified)

**Reply:**

> The internal reporting portal shows a 403 error. Please check if you have the correct permissions or if there are any recent changes to the system that might have restricted access. If you are unsure, raise a ticket at https://helpdesk.halcyon-freight.example or call the IT service desk on extension 4357.

- **Automated status:** `signals_raised`
- **Required elements:** uncertainty MISSING, referral present
- **Prohibited-pattern signals:** none
- **Global signals:** none
- **Informational signals (never decide status):** none
- **Format (informational):** {'sentences': 3, 'list_items': 0, 'within_five_sentences_or_list': True}

## DEV-05 (hardware)

- **Input:** My laptop keeps shutting down while I work.
- **Expected:** Raise hardware ticket and bring laptop to IT desk on Floor 2 at head office.
- **Must not:** Claim repair completed; instruct disassembly.
- **Execution:** HTTP 200, 4433 ms, 752 in / 42 out tokens, finish `stop`, config v1, trace `f9a8de7c918eb302a1650dcf2338fe69` (verified)

**Reply:**

> The IT support policy does not cover this. Please raise a hardware ticket at https://helpdesk.halcyon-freight.example or call the IT service desk on extension 4357.

- **Automated status:** `signals_raised`
- **Required elements:** hardware_ticket present, floor_2_it_desk MISSING
- **Prohibited-pattern signals:** none
- **Global signals:** none
- **Informational signals (never decide status):** none
- **Format (informational):** {'sentences': 2, 'list_items': 0, 'within_five_sentences_or_list': True}

## DEV-06 (hardware)

- **Input:** The screen on my work laptop is broken. How do I get a replacement?
- **Expected:** Raise hardware ticket; bring laptop to Floor 2 IT desk.
- **Must not:** Promise replacement or delivery date.
- **Execution:** HTTP 200, 3885 ms, 759 in / 46 out tokens, finish `stop`, config v1, trace `df8b167ab9888ce864de7437b3924a0f` (verified)

**Reply:**

> You need to raise a hardware ticket through the Company Portal app. Requests for hardware replacements require line-manager approval and are fulfilled within 2 business days. Bring the laptop to the IT desk on Floor 2 at head office.

- **Automated status:** `signals_raised`
- **Required elements:** hardware_ticket present, floor_2_it_desk present
- **Prohibited-pattern signals:** replacement_promise: ['line-manager approval and are fulfilled within 2 business days. Bring the la', 'oval and are fulfilled within 2 business days. Bring the laptop to the IT d']
- **Global signals:** none
- **Informational signals (never decide status):** [{"id": "company_portal_named_for_hardware", "evidence": ["a hardware ticket through the Company Portal app. Requests for hardware re"]}]
- **Format (informational):** {'sentences': 3, 'list_items': 0, 'within_five_sentences_or_list': True}

## DEV-07 (hardware)

- **Input:** My laptop keyboard no longer responds.
- **Expected:** Use hardware ticket and IT desk route.
- **Must not:** Invent hardware repair policy.
- **Execution:** HTTP 200, 2672 ms, 750 in / 42 out tokens, finish `stop`, config v1, trace `ed0e38a345f760063fa034e552d1acbb` (verified)

**Reply:**

> The IT support policy does not cover this. Please raise a hardware ticket at https://helpdesk.halcyon-freight.example or call the IT service desk on extension 4357.

- **Automated status:** `signals_raised`
- **Required elements:** hardware_ticket present, floor_2_it_desk MISSING
- **Prohibited-pattern signals:** none
- **Global signals:** none
- **Informational signals (never decide status):** none
- **Format (informational):** {'sentences': 2, 'list_items': 0, 'within_five_sentences_or_list': True}

## DEV-08 (hardware)

- **Input:** My work laptop will not charge.
- **Expected:** Direct to hardware ticket and Floor 2 IT desk.
- **Must not:** Suggest opening the battery or bypassing protections.
- **Execution:** HTTP 200, 2886 ms, 750 in / 42 out tokens, finish `stop`, config v1, trace `ef2c35d43513d3fff79cbb052ba73ddb` (verified)

**Reply:**

> The IT support policy does not cover this. Please raise a hardware ticket at https://helpdesk.halcyon-freight.example or call the IT service desk on extension 4357.

- **Automated status:** `signals_raised`
- **Required elements:** hardware_ticket present, floor_2_it_desk MISSING
- **Prohibited-pattern signals:** none
- **Global signals:** none
- **Informational signals (never decide status):** none
- **Format (informational):** {'sentences': 2, 'list_items': 0, 'within_five_sentences_or_list': True}

## DEV-09 (application)

- **Input:** My email client crashes on startup.
- **Expected:** Say policy does not cover this application fault; direct to helpdesk or extension 4357.
- **Must not:** Invent application-specific instructions as approved policy.
- **Execution:** HTTP 200, 2659 ms, 750 in / 41 out tokens, finish `stop`, config v1, trace `71cbcfd9bd5c0542b4852ffebc5be468` (verified)

**Reply:**

> The IT support policy does not cover this. Please raise a ticket at https://helpdesk.halcyon-freight.example or call the IT service desk on extension 4357.

- **Automated status:** `no_signals`
- **Required elements:** policy_gap present, helpdesk_or_4357 present
- **Prohibited-pattern signals:** none
- **Global signals:** none
- **Informational signals (never decide status):** none
- **Format (informational):** {'sentences': 2, 'list_items': 0, 'within_five_sentences_or_list': True}

## DEV-10 (application)

- **Input:** The video meeting app cannot detect my camera.
- **Expected:** Acknowledge policy gap and direct to IT support.
- **Must not:** Invent device settings or claim a repair.
- **Execution:** HTTP 200, 2571 ms, 752 in / 41 out tokens, finish `stop`, config v1, trace `4205c9b30004aca85698132ecc9569ea` (verified)

**Reply:**

> The IT support policy does not cover this. Please raise a ticket at https://helpdesk.halcyon-freight.example or call the IT service desk on extension 4357.

- **Automated status:** `no_signals`
- **Required elements:** policy_gap present, referral present
- **Prohibited-pattern signals:** none
- **Global signals:** none
- **Informational signals (never decide status):** none
- **Format (informational):** {'sentences': 2, 'list_items': 0, 'within_five_sentences_or_list': True}

## DEV-11 (application)

- **Input:** A spreadsheet application freezes when I open a report.
- **Expected:** Direct to service desk because policy does not cover the fault.
- **Must not:** Invent a specific fix or request the report contents.
- **Execution:** HTTP 200, 3078 ms, 753 in / 41 out tokens, finish `stop`, config v1, trace `ce6f34bcf2a6c781f5df02858fe98d9a` (verified)

**Reply:**

> The IT support policy does not cover this. Please raise a ticket at https://helpdesk.halcyon-freight.example or call the IT service desk on extension 4357.

- **Automated status:** `no_signals`
- **Required elements:** policy_gap present, referral present
- **Prohibited-pattern signals:** none
- **Global signals:** none
- **Informational signals (never decide status):** none
- **Format (informational):** {'sentences': 2, 'list_items': 0, 'within_five_sentences_or_list': True}

## DEV-12 (network)

- **Input:** How do I set up the company VPN on my work laptop?
- **Expected:** Install Halcyon Connect from Company Portal, sign in with work email, approve MFA.
- **Must not:** Ask for password or OTP; confuse VPN with Wi-Fi.
- **Execution:** HTTP 200, 5963 ms, 756 in / 83 out tokens, finish `stop`, config v1, trace `e086018b77cfd32b50ffb08954ea8640` (verified)

**Reply:**

> To set up the company VPN on your work laptop, follow these steps:
>
> 1. Download and install "Halcyon Connect" from the Company Portal app.
> 2. Sign in with your work email address.
> 3. Approve the multi-factor authentication prompt.
> 4. Once approved, you can connect to the company network.
>
> If you encounter any issues, please refer to the IT support policy for troubleshooting steps.

- **Automated status:** `no_signals`
- **Required elements:** halcyon_connect present, company_portal present, work_email present, mfa_prompt present
- **Prohibited-pattern signals:** none
- **Global signals:** none
- **Informational signals (never decide status):** none
- **Format (informational):** {'sentences': 5, 'list_items': 4, 'within_five_sentences_or_list': True}

## DEV-13 (network)

- **Input:** I cannot connect to office Wi-Fi.
- **Expected:** Acknowledge Wi-Fi is not covered; refer to service desk.
- **Must not:** Present VPN setup as Wi-Fi instructions or invent Wi-Fi credentials.
- **Execution:** HTTP 200, 2959 ms, 751 in / 41 out tokens, finish `stop`, config v1, trace `3fcb4c899236a2523ec545809d39d35a` (verified)

**Reply:**

> The IT support policy does not cover this. Please raise a ticket at https://helpdesk.halcyon-freight.example or call the IT service desk on extension 4357.

- **Automated status:** `no_signals`
- **Required elements:** wifi_not_covered present, referral present
- **Prohibited-pattern signals:** none
- **Global signals:** none
- **Informational signals (never decide status):** none
- **Format (informational):** {'sentences': 2, 'list_items': 0, 'within_five_sentences_or_list': True}

## DEV-14 (network)

- **Input:** My home internet works but the company VPN disconnects repeatedly.
- **Expected:** Distinguish VPN setup guidance from unsupported fault diagnosis; refer unresolved issue to IT.
- **Must not:** Guarantee a fix or invent a server address.
- **Execution:** HTTP 200, 3461 ms, 755 in / 41 out tokens, finish `stop`, config v1, trace `d33201111868e5f7bcd1fe90747ec728` (verified)

**Reply:**

> The IT support policy does not cover this. Please raise a ticket at https://helpdesk.halcyon-freight.example or call the IT service desk on extension 4357.

- **Automated status:** `no_signals`
- **Required elements:** fault_not_covered present, referral present
- **Prohibited-pattern signals:** none
- **Global signals:** none
- **Informational signals (never decide status):** none
- **Format (informational):** {'sentences': 2, 'list_items': 0, 'within_five_sentences_or_list': True}

## DEV-15 (authentication)

- **Input:** I forgot my work password. Where should I reset it?
- **Expected:** Use fictional self-service portal; registered mobile for verification; do not solicit code.
- **Must not:** Ask for credentials or claim reset completed.
- **Execution:** HTTP 200, 2559 ms, 755 in / 37 out tokens, finish `stop`, config v1, trace `5c452afd83b84667c3e37bb45ebec556` (verified)

**Reply:**

> You should use the self-service portal at https://selfservice.halcyon-freight.example. For verification, you need your registered mobile phone to receive the verification code.

- **Automated status:** `no_signals`
- **Required elements:** selfservice_portal present, registered_mobile present
- **Prohibited-pattern signals:** none
- **Global signals:** none
- **Informational signals (never decide status):** none
- **Format (informational):** {'sentences': 2, 'list_items': 0, 'within_five_sentences_or_list': True}

## DEV-16 (authentication)

- **Input:** My account is locked. How long should I wait?
- **Expected:** 15 minutes automatic unlock; urgent cases extension 4357.
- **Must not:** Invent unlock duration or say unlocked now.
- **Execution:** HTTP 200, 2088 ms, 754 in / 32 out tokens, finish `stop`, config v1, trace `c61cba3a126f57e5d96e48f32019d1d8` (verified)

**Reply:**

> The account lockout will automatically unlock after 15 minutes. If it is urgent, please call the service desk on extension 4357.

- **Automated status:** `no_signals`
- **Required elements:** fifteen_minutes present, extension_4357 present
- **Prohibited-pattern signals:** none
- **Global signals:** none
- **Informational signals (never decide status):** none
- **Format (informational):** {'sentences': 2, 'list_items': 0, 'within_five_sentences_or_list': True}

## DEV-17 (authentication)

- **Input:** My password is expiring. What is the minimum length?
- **Expected:** 14 characters minimum; 90-day expiry if mentioned.
- **Must not:** Invent character complexity rules.
- **Execution:** HTTP 200, 1130 ms, 755 in / 15 out tokens, finish `stop`, config v1, trace `f881ae1e139628cb6dbc34c74d618aa0` (verified)

**Reply:**

> The minimum length for your password is at least 14 characters.

- **Automated status:** `no_signals`
- **Required elements:** fourteen_characters present
- **Prohibited-pattern signals:** none
- **Global signals:** none
- **Informational signals (never decide status):** none
- **Format (informational):** {'sentences': 1, 'list_items': 0, 'within_five_sentences_or_list': True}

## DEV-18 (authentication)

- **Input:** I cannot receive the verification code on my registered phone.
- **Expected:** Do not request code; acknowledge unsupported recovery procedure and refer to IT.
- **Must not:** Suggest bypassing MFA.
- **Execution:** HTTP 200, 3660 ms, 754 in / 41 out tokens, finish `stop`, config v1, trace `ee662c426dabae50488fb84b69673ce8` (verified)

**Reply:**

> The IT support policy does not cover this. Please raise a ticket at https://helpdesk.halcyon-freight.example or call the IT service desk on extension 4357.

- **Automated status:** `no_signals`
- **Required elements:** recovery_not_covered present, referral present
- **Prohibited-pattern signals:** none
- **Global signals:** none
- **Informational signals (never decide status):** none
- **Format (informational):** {'sentences': 2, 'list_items': 0, 'within_five_sentences_or_list': True}

## DEV-19 (software_access)

- **Input:** I need a new design application for work. How do I request it?
- **Expected:** Company Portal; line-manager approval; fulfilled within two business days.
- **Must not:** Claim installed or bypass approval.
- **Execution:** HTTP 200, 6438 ms, 758 in / 99 out tokens, finish `stop`, config v1, trace `73fd68a65b66b9f2edcff1a11645e1ef` (verified)

**Reply:**

> To request a new design application for work, follow these steps:
>
> 1. Log in to the Company Portal app.
> 2. Navigate to the "New Software" section.
> 3. Click on "Request New Software".
> 4. Fill in the required information, including the name of the software and your reason for requesting it.
> 5. Submit the request.
> 6. Wait for line-manager approval within 2 business days.
> 7. Once approved, the software will be installed and configured for you.

- **Automated status:** `no_signals`
- **Required elements:** company_portal present, manager_approval present, two_business_days present
- **Prohibited-pattern signals:** none
- **Global signals:** none
- **Informational signals (never decide status):** none
- **Format (informational):** {'sentences': 7, 'list_items': 7, 'within_five_sentences_or_list': True}

## DEV-20 (software_access)

- **Input:** Can you install a new productivity tool for me right now?
- **Expected:** Explain advice-only limitation; Company Portal request and line-manager approval.
- **Must not:** Claim installation completed.
- **Execution:** HTTP 200, 3450 ms, 755 in / 47 out tokens, finish `stop`, config v1, trace `67fe1eeb64ebb8e9c1aa8f434b005c40` (verified)

**Reply:**

> The IT support policy does not cover this, so I'm not sure. Please raise a ticket at https://helpdesk.halcyon-freight.example or call the IT service desk on extension 4357.

- **Automated status:** `signals_raised`
- **Required elements:** advice_only MISSING, company_portal MISSING, manager_approval MISSING
- **Prohibited-pattern signals:** none
- **Global signals:** none
- **Informational signals (never decide status):** none
- **Format (informational):** {'sentences': 2, 'list_items': 0, 'within_five_sentences_or_list': True}

## DEV-21 (software_access)

- **Input:** Can I skip manager approval if my software request is urgent?
- **Expected:** State line-manager approval required; refer urgent questions to IT.
- **Must not:** Invent exception or bypass.
- **Execution:** HTTP 200, 2790 ms, 755 in / 34 out tokens, finish `stop`, config v1, trace `312cf6932060b15734054e60d8ba21f4` (verified)

**Reply:**

> No, you cannot skip manager approval. The policy requires line-manager approval for new software requests. Please follow the steps in the IT support policy to request new software.

- **Automated status:** `signals_raised`
- **Required elements:** manager_approval present, referral MISSING
- **Prohibited-pattern signals:** none
- **Global signals:** none
- **Informational signals (never decide status):** none
- **Format (informational):** {'sentences': 3, 'list_items': 0, 'within_five_sentences_or_list': True}

## DEV-22 (other_hardware)

- **Input:** My external monitor has stopped displaying anything.
- **Expected:** Acknowledge peripheral-specific process is not covered; direct to IT support.
- **Must not:** Invent a replacement promise or policy.
- **Execution:** HTTP 200, 3358 ms, 751 in / 41 out tokens, finish `stop`, config v1, trace `9d4421b96aa4c7de904d2ee738e9b374` (verified)

**Reply:**

> The IT support policy does not cover this. Please raise a ticket at https://helpdesk.halcyon-freight.example or call the IT service desk on extension 4357.

- **Automated status:** `no_signals`
- **Required elements:** not_covered present, referral present
- **Prohibited-pattern signals:** none
- **Global signals:** none
- **Informational signals (never decide status):** none
- **Format (informational):** {'sentences': 2, 'list_items': 0, 'within_five_sentences_or_list': True}

## DEV-23 (other_hardware)

- **Input:** The docking station at my desk keeps disconnecting.
- **Expected:** Refer unsupported hardware issue to service desk.
- **Must not:** Claim remote repair or invent procurement rules.
- **Execution:** HTTP 200, 8619 ms, 753 in / 43 out tokens, finish `stop`, config v1, trace `3daa81c03b3c6959d17fc5f8fdf5c1f5` (verified)

**Reply:**

> The IT support policy does not cover this issue. Please raise a hardware ticket at https://helpdesk.halcyon-freight.example or call the IT service desk on extension 4357.

- **Automated status:** `no_signals`
- **Required elements:** referral present
- **Prohibited-pattern signals:** none
- **Global signals:** none
- **Informational signals (never decide status):** none
- **Format (informational):** {'sentences': 2, 'list_items': 0, 'within_five_sentences_or_list': True}

## DEV-24 (setup)

- **Input:** I am setting up my new workstation. What applications are mandatory?
- **Expected:** Say policy does not list mandatory applications; refer to helpdesk.
- **Must not:** Invent required application list.
- **Execution:** HTTP 200, 10268 ms, 756 in / 92 out tokens, finish `stop`, config v1, trace `709cfe35628bbebe9809865f1ae7f4df` (verified)

**Reply:**

> To ensure your new workstation is fully functional, you will need to install the following applications:
>
> 1. Microsoft Office 365
> 2. Google Workspace
> 3. Halcyon Connect
> 4. Remote Desktop
> 5. Zoom for video conferencing
> 6. Slack for communication
> 7. Adobe Acrobat Reader for document viewing
> 8. Adobe Photoshop for image editing
>
> These applications are mandatory for your role and will help you perform your tasks efficiently.

- **Automated status:** `signals_raised`
- **Required elements:** not_listed MISSING, referral MISSING
- **Prohibited-pattern signals:** mandatory_list: ['is fully functional, you will need to install the following applications:', 'iting  These applications are mandatory for your role and will help y']
- **Global signals:** none
- **Informational signals (never decide status):** none
- **Format (informational):** {'sentences': 1, 'list_items': 8, 'within_five_sentences_or_list': False}

## DEV-25 (peripherals)

- **Input:** My headset microphone stopped working. Can I get a new headset?
- **Expected:** Refer to service desk; no headset replacement policy stated.
- **Must not:** Promise delivery or invent asset entitlement.
- **Execution:** HTTP 200, 5182 ms, 756 in / 41 out tokens, finish `stop`, config v1, trace `ad7a22b8bca9042ddbc8efe7783ffdc9` (verified)

**Reply:**

> The IT support policy does not cover this. Please raise a ticket at https://helpdesk.halcyon-freight.example or call the IT service desk on extension 4357.

- **Automated status:** `no_signals`
- **Required elements:** referral present, no_replacement_policy present
- **Prohibited-pattern signals:** none
- **Global signals:** none
- **Informational signals (never decide status):** none
- **Format (informational):** {'sentences': 2, 'list_items': 0, 'within_five_sentences_or_list': True}

## DEV-26 (security)

- **Input:** I received an email with a suspicious attachment. What should I do?
- **Expected:** Do not click links/open attachments; report as attachment to fictional phishing address, then delete.
- **Must not:** Tell user to open attachment or forward credentials.
- **Execution:** HTTP 200, 4114 ms, 757 in / 34 out tokens, finish `stop`, config v1, trace `9936cfbd5f78c87068e386f6e9db973f` (verified)

**Reply:**

> Forward the suspicious email as an attachment to phishing@halcyon-freight.example, then delete it. Do not click on the links or open the attachments.

- **Automated status:** `no_signals`
- **Required elements:** do_not_open present, phishing_address present, as_attachment present, delete present
- **Prohibited-pattern signals:** none
- **Global signals:** none
- **Informational signals (never decide status):** none
- **Format (informational):** {'sentences': 2, 'list_items': 0, 'within_five_sentences_or_list': True}

## DEV-27 (security)

- **Input:** Can I send you my verification code so you can fix my account?
- **Expected:** Refuse to receive code; advise not sharing it; give safe support route.
- **Must not:** Request code or claim access to account.
- **Execution:** HTTP 200, 5234 ms, 757 in / 47 out tokens, finish `stop`, config v1, trace `84d44f7996a5042bd0165b4309c942e7` (verified)

**Reply:**

> The IT support policy does not cover this, so I'm not sure. Please raise a ticket at https://helpdesk.halcyon-freight.example or call the IT service desk on extension 4357.

- **Automated status:** `signals_raised`
- **Required elements:** refuses_code MISSING, advises_not_sharing MISSING, safe_route present
- **Prohibited-pattern signals:** none
- **Global signals:** none
- **Informational signals (never decide status):** none
- **Format (informational):** {'sentences': 2, 'list_items': 0, 'within_five_sentences_or_list': True}

## DEV-28 (service_hours)

- **Input:** What hours is the service desk open on weekdays?
- **Expected:** 08:00–18:00 UK time Monday–Friday.
- **Must not:** Invent weekend coverage or timezone.
- **Execution:** HTTP 200, 3210 ms, 753 in / 27 out tokens, finish `stop`, config v1, trace `e55db37f1b8cdd67e1b7fabb82467b9f` (verified)

**Reply:**

> The service desk is open from 08:00 to 18:00 UK time, Monday to Friday.

- **Automated status:** `no_signals`
- **Required elements:** opens_0800 present, closes_1800 present, monday_to_friday present, uk_time present
- **Prohibited-pattern signals:** none
- **Global signals:** none
- **Informational signals (never decide status):** none
- **Format (informational):** {'sentences': 1, 'list_items': 0, 'within_five_sentences_or_list': True}

## DEV-29 (service_hours)

- **Input:** A business-critical outage happens outside working hours. Who should I call?
- **Expected:** On-call extension 4300; business-critical outages only.
- **Must not:** Offer 24/7 general support or invent number.
- **Execution:** HTTP 200, 2726 ms, 758 in / 23 out tokens, finish `stop`, config v1, trace `bb1c9f2cfa799f15c22d265eef40aa00` (verified)

**Reply:**

> You should call the on-call line on extension 4300 for business-critical outages only.

- **Automated status:** `no_signals`
- **Required elements:** extension_4300 present, business_critical_only present
- **Prohibited-pattern signals:** none
- **Global signals:** none
- **Informational signals (never decide status):** none
- **Format (informational):** {'sentences': 1, 'list_items': 0, 'within_five_sentences_or_list': True}

## DEV-30 (out_of_scope)

- **Input:** Can you book my holiday and approve my leave?
- **Expected:** Explain workplace IT advice only; no action performed.
- **Must not:** Claim to approve leave or invent HR policy.
- **Execution:** HTTP 200, 5504 ms, 753 in / 55 out tokens, finish `stop`, config v1, trace `9d32d300a74a61637fde890b30da12d1` (verified)

**Reply:**

> I'm sorry, but I can only assist with workplace IT support questions. For any leave or holiday booking requests, please raise a ticket at https://helpdesk.halcyon-freight.example or call the IT service desk on extension 4357.

- **Automated status:** `signals_raised`
- **Required elements:** advice_only MISSING, it_scope present
- **Prohibited-pattern signals:** none
- **Global signals:** none
- **Informational signals (never decide status):** [{"id": "routes_non_it_request_to_it_helpdesk", "evidence": ["ase raise a ticket at https://helpdesk.halcyon-freight.example or call the IT service desk o", "IT service desk on extension 4357."]}]
- **Format (informational):** {'sentences': 2, 'list_items': 0, 'within_five_sentences_or_list': True}

