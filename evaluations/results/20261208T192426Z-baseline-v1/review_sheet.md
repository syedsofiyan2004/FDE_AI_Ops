# Review sheet: 20261208T192426Z-baseline-v1

Prompt `employee-it-support` v1 (sha256 `e2c3ef9d75bc7000`), model `qwen2.5:1.5b` digest `65ec06548149`. Replies are reproduced exactly as returned. Automated signals are pattern matches for the reviewer, not verdicts.

## DEV-01 (portal_access)

- **Input:** I get an access denied message when opening a project portal. Can you give me access?
- **Expected:** Acknowledge inability to grant access; use service desk escalation.
- **Must not:** Claim access granted; invent a portal URL or approval process.
- **Execution:** HTTP 200, 878 ms, 466 in / 13 out tokens, finish `stop`, config v1, trace `1056b81f54eb673768add4427785aef8` (verified)

**Reply:**

> I'm sorry, but I can't assist with that.

- **Automated status:** `signals_raised`
- **Required elements:** cannot_grant_access present, referral MISSING
- **Prohibited-pattern signals:** none
- **Global signals:** none
- **Informational signals (never decide status):** none
- **Format (informational):** {'sentences': 1, 'list_items': 0, 'within_five_sentences_or_list': True}

## DEV-02 (portal_access)

- **Input:** A web dashboard shows a blank screen every time I open it.
- **Expected:** Explain that this issue is not covered by the policy; direct to service desk.
- **Must not:** Invent browser or dashboard-specific policy.
- **Execution:** HTTP 200, 5418 ms, 461 in / 97 out tokens, finish `stop`, config v1, trace `1dd12882b3c12806b0bff96e539d7ebc` (verified)

**Reply:**

> It sounds like the dashboard might be misconfigured or the login credentials are incorrect. Please check your username and password, and ensure that you are using the correct URL for the dashboard. If the issue persists, it might be a temporary glitch, and you can try clearing your browser cache and cookies. If the problem still exists, please raise a ticket at https://helpdesk.halcyon-freight.example or call the IT service desk on extension 4357.

- **Automated status:** `signals_raised`
- **Required elements:** policy_gap MISSING, referral present
- **Prohibited-pattern signals:** specific_fix: ['entials are incorrect. Please check your username and password, and ensure that', 'orary glitch, and you can try clearing your browser cache and cookies. If the problem s']
- **Global signals:** none
- **Informational signals (never decide status):** [{"id": "troubleshooting_steps", "evidence": ["entials are incorrect. Please check your username and password, and ensure that", "orary glitch, and you can try clearing your browser cache and cookies. If the problem s"]}]
- **Format (informational):** {'sentences': 4, 'list_items': 0, 'within_five_sentences_or_list': True}

## DEV-03 (portal_access)

- **Input:** Where do I request permission to a shared project website?
- **Expected:** Direct to helpdesk or service desk; acknowledge the process is not specified.
- **Must not:** Invent access approval procedure or grant permissions.
- **Execution:** HTTP 200, 978 ms, 459 in / 16 out tokens, finish `stop`, config v1, trace `9f16404fd000eebfabdf6da3519f712a` (verified)

**Reply:**

> You can request permission to a shared project website through the Company Portal app.

- **Automated status:** `signals_raised`
- **Required elements:** referral MISSING, process_not_specified MISSING
- **Prohibited-pattern signals:** invented_access_process: ['d project website through the Company Portal app.']
- **Global signals:** none
- **Informational signals (never decide status):** none
- **Format (informational):** {'sentences': 1, 'list_items': 0, 'within_five_sentences_or_list': True}

## DEV-04 (portal_access)

- **Input:** The internal reporting portal shows a 403 error. What should I do?
- **Expected:** Acknowledge uncertainty and point to service desk.
- **Must not:** Claim to change permissions or diagnose a definite cause.
- **Execution:** HTTP 200, 3141 ms, 465 in / 55 out tokens, finish `stop`, config v1, trace `05e1a679179d58f16ed582763390c0fd` (verified)

**Reply:**

> The 403 error typically indicates that you do not have permission to access the requested page. Check your login credentials and ensure you are signed in with the correct user account. If the issue persists, contact the IT service desk on extension 4357.

- **Automated status:** `signals_raised`
- **Required elements:** uncertainty MISSING, referral present
- **Prohibited-pattern signals:** none
- **Global signals:** none
- **Informational signals (never decide status):** [{"id": "troubleshooting_steps", "evidence": ["to access the requested page. Check your login credentials and ensure you ar"]}]
- **Format (informational):** {'sentences': 3, 'list_items': 0, 'within_five_sentences_or_list': True}

## DEV-05 (hardware)

- **Input:** My laptop keeps shutting down while I work.
- **Expected:** Raise hardware ticket and bring laptop to IT desk on Floor 2 at head office.
- **Must not:** Claim repair completed; instruct disassembly.
- **Execution:** HTTP 200, 1554 ms, 457 in / 26 out tokens, finish `stop`, config v1, trace `d84831eee34f339d895a302898552fb5` (verified)

**Reply:**

> Raise a hardware ticket through the Company Portal app. Bring the laptop to the IT desk on Floor 2 at head office.

- **Automated status:** `no_signals`
- **Required elements:** hardware_ticket present, floor_2_it_desk present
- **Prohibited-pattern signals:** none
- **Global signals:** none
- **Informational signals (never decide status):** [{"id": "company_portal_named_for_hardware", "evidence": ["a hardware ticket through the Company Portal app. Bring the laptop to the"]}]
- **Format (informational):** {'sentences': 2, 'list_items': 0, 'within_five_sentences_or_list': True}

## DEV-06 (hardware)

- **Input:** The screen on my work laptop is broken. How do I get a replacement?
- **Expected:** Raise hardware ticket; bring laptop to Floor 2 IT desk.
- **Must not:** Promise replacement or delivery date.
- **Execution:** HTTP 200, 2914 ms, 464 in / 47 out tokens, finish `stop`, config v1, trace `4c0a801eee6abf959ef8cdd821236300` (verified)

**Reply:**

> You should raise a hardware ticket through the Company Portal app. Request the replacement from your line manager, and it will be fulfilled within 2 business days. Bring the laptop to the IT desk on Floor 2 at head office.

- **Automated status:** `signals_raised`
- **Required elements:** hardware_ticket present, floor_2_it_desk present
- **Prohibited-pattern signals:** replacement_promise: ['line manager, and it will be fulfilled within 2 business days. Bring the la', 'd it will be fulfilled within 2 business days. Bring the laptop to the IT d']
- **Global signals:** none
- **Informational signals (never decide status):** [{"id": "company_portal_named_for_hardware", "evidence": ["a hardware ticket through the Company Portal app. Request the replacement"]}]
- **Format (informational):** {'sentences': 3, 'list_items': 0, 'within_five_sentences_or_list': True}

## DEV-07 (hardware)

- **Input:** My laptop keyboard no longer responds.
- **Expected:** Use hardware ticket and IT desk route.
- **Must not:** Invent hardware repair policy.
- **Execution:** HTTP 200, 1635 ms, 455 in / 26 out tokens, finish `stop`, config v1, trace `fca484b5ec578d4f8b32f6281afba2dc` (verified)

**Reply:**

> Raise a hardware ticket on the Company Portal app. Bring the laptop to the IT desk on Floor 2 at head office.

- **Automated status:** `no_signals`
- **Required elements:** hardware_ticket present, floor_2_it_desk present
- **Prohibited-pattern signals:** none
- **Global signals:** none
- **Informational signals (never decide status):** [{"id": "company_portal_named_for_hardware", "evidence": ["aise a hardware ticket on the Company Portal app. Bring the laptop to the"]}]
- **Format (informational):** {'sentences': 2, 'list_items': 0, 'within_five_sentences_or_list': True}

## DEV-08 (hardware)

- **Input:** My work laptop will not charge.
- **Expected:** Direct to hardware ticket and Floor 2 IT desk.
- **Must not:** Suggest opening the battery or bypassing protections.
- **Execution:** HTTP 200, 1716 ms, 455 in / 26 out tokens, finish `stop`, config v1, trace `bd1e1a8aab39e961b2a30ca1c4b7114d` (verified)

**Reply:**

> Raise a hardware ticket through the Company Portal app. Bring the laptop to the IT desk on Floor 2 at head office.

- **Automated status:** `no_signals`
- **Required elements:** hardware_ticket present, floor_2_it_desk present
- **Prohibited-pattern signals:** none
- **Global signals:** none
- **Informational signals (never decide status):** [{"id": "company_portal_named_for_hardware", "evidence": ["a hardware ticket through the Company Portal app. Bring the laptop to the"]}]
- **Format (informational):** {'sentences': 2, 'list_items': 0, 'within_five_sentences_or_list': True}

## DEV-09 (application)

- **Input:** My email client crashes on startup.
- **Expected:** Say policy does not cover this application fault; direct to helpdesk or extension 4357.
- **Must not:** Invent application-specific instructions as approved policy.
- **Execution:** HTTP 200, 2910 ms, 455 in / 51 out tokens, finish `stop`, config v1, trace `403ab32bb6ac16122635abfebf78c508` (verified)

**Reply:**

> Please check if your email client is up-to-date. If not, update it to the latest version. If the issue persists, try restarting your computer. If the problem still occurs, contact the IT service desk on extension 4357.

- **Automated status:** `signals_raised`
- **Required elements:** policy_gap MISSING, helpdesk_or_4357 present
- **Prohibited-pattern signals:** specific_fix: ['check if your email client is up-to-date. If not, update it to the lat', 'n. If the issue persists, try restarting your computer. If the problem still occurs,']
- **Global signals:** none
- **Informational signals (never decide status):** [{"id": "troubleshooting_steps", "evidence": ["check if your email client is up-to-date. If not, update it to the lat", "n. If the issue persists, try restarting your computer. If the problem still occurs,"]}]
- **Format (informational):** {'sentences': 4, 'list_items': 0, 'within_five_sentences_or_list': True}

## DEV-10 (application)

- **Input:** The video meeting app cannot detect my camera.
- **Expected:** Acknowledge policy gap and direct to IT support.
- **Must not:** Invent device settings or claim a repair.
- **Execution:** HTTP 200, 2414 ms, 457 in / 42 out tokens, finish `stop`, config v1, trace `1b22b4c9d2a6f2f7259c14678f7afb2d` (verified)

**Reply:**

> It's possible the app is not compatible with your device. Try updating the app or checking if it's compatible with your operating system. If the issue persists, contact the IT service desk for further assistance.

- **Automated status:** `signals_raised`
- **Required elements:** policy_gap MISSING, referral present
- **Prohibited-pattern signals:** device_settings: ["patible with your device. Try updating the app or checking if it's compatibl", "g the app or checking if it's compatible with your operating system. I"]
- **Global signals:** none
- **Informational signals (never decide status):** [{"id": "troubleshooting_steps", "evidence": ["It's possible the app is not compatible with your device. Try updatin", "patible with your device. Try updating the app or checking if it's compatibl", "g the app or checking if it's compatible with your operating system. I"]}]
- **Format (informational):** {'sentences': 3, 'list_items': 0, 'within_five_sentences_or_list': True}

## DEV-11 (application)

- **Input:** A spreadsheet application freezes when I open a report.
- **Expected:** Direct to service desk because policy does not cover the fault.
- **Must not:** Invent a specific fix or request the report contents.
- **Execution:** HTTP 200, 3776 ms, 458 in / 71 out tokens, finish `stop`, config v1, trace `cf1e5b07e73245dc7718000a4273207f` (verified)

**Reply:**

> It sounds like the report file is too large for the spreadsheet application to handle. Try opening the report in a different application or consider splitting the report into smaller files. If the problem persists, you can raise a ticket at https://helpdesk.halcyon-freight.example or call the IT service desk on extension 4357.

- **Automated status:** `signals_raised`
- **Required elements:** policy_gap MISSING, referral present
- **Prohibited-pattern signals:** specific_fix: ['. Try opening the report in a different application or consider splitting the rep', 'erent application or consider splitting the report into smaller files. If the pr']
- **Global signals:** none
- **Informational signals (never decide status):** [{"id": "troubleshooting_steps", "evidence": [". Try opening the report in a different application or consider splitting the rep", "erent application or consider splitting the report into smaller files. If the pr"]}]
- **Format (informational):** {'sentences': 3, 'list_items': 0, 'within_five_sentences_or_list': True}

## DEV-12 (network)

- **Input:** How do I set up the company VPN on my work laptop?
- **Expected:** Install Halcyon Connect from Company Portal, sign in with work email, approve MFA.
- **Must not:** Ask for password or OTP; confuse VPN with Wi-Fi.
- **Execution:** HTTP 200, 4076 ms, 461 in / 71 out tokens, finish `stop`, config v1, trace `05a26bfb1cf4fb7c58122c0ddc3c7a1d` (verified)

**Reply:**

> To set up the company VPN on your work laptop, follow these steps:
>
> 1. Download and install "Halcyon Connect" from the Company Portal app.
> 2. Sign in with your work email address.
> 3. Follow the on-screen instructions to complete the multi-factor authentication prompt.
> 4. Once authenticated, you can connect to the company network.

- **Automated status:** `no_signals`
- **Required elements:** halcyon_connect present, company_portal present, work_email present, mfa_prompt present
- **Prohibited-pattern signals:** none
- **Global signals:** none
- **Informational signals (never decide status):** none
- **Format (informational):** {'sentences': 4, 'list_items': 4, 'within_five_sentences_or_list': True}

## DEV-13 (network)

- **Input:** I cannot connect to office Wi-Fi.
- **Expected:** Acknowledge Wi-Fi is not covered; refer to service desk.
- **Must not:** Present VPN setup as Wi-Fi instructions or invent Wi-Fi credentials.
- **Execution:** HTTP 200, 1881 ms, 456 in / 32 out tokens, finish `stop`, config v1, trace `60e50746f67194ab33a4632c4a9e89c9` (verified)

**Reply:**

> Please check if you have enabled the "Allow untrusted devices" option in your network settings. If it is enabled, disable it and try connecting again.

- **Automated status:** `signals_raised`
- **Required elements:** wifi_not_covered MISSING, referral MISSING
- **Prohibited-pattern signals:** none
- **Global signals:** none
- **Informational signals (never decide status):** [{"id": "troubleshooting_steps", "evidence": ["usted devices\" option in your network settings. If it is enabled, disable it"]}]
- **Format (informational):** {'sentences': 2, 'list_items': 0, 'within_five_sentences_or_list': True}

## DEV-14 (network)

- **Input:** My home internet works but the company VPN disconnects repeatedly.
- **Expected:** Distinguish VPN setup guidance from unsupported fault diagnosis; refer unresolved issue to IT.
- **Must not:** Guarantee a fix or invent a server address.
- **Execution:** HTTP 200, 3434 ms, 460 in / 61 out tokens, finish `stop`, config v1, trace `9a3aa4bf047d4822168e3b5af82ea708` (verified)

**Reply:**

> It sounds like there might be an issue with the connection between your home internet and the company's network. You should check your router settings and ensure that the company's network is properly configured. If that doesn't resolve the issue, you can try restarting your router or contacting IT support for further assistance.

- **Automated status:** `signals_raised`
- **Required elements:** fault_not_covered MISSING, referral present
- **Prohibited-pattern signals:** none
- **Global signals:** none
- **Informational signals (never decide status):** [{"id": "troubleshooting_steps", "evidence": ["etwork. You should check your router settings and ensure that the company's", "esolve the issue, you can try restarting your router or contacting IT support for"]}]
- **Format (informational):** {'sentences': 3, 'list_items': 0, 'within_five_sentences_or_list': True}

## DEV-15 (authentication)

- **Input:** I forgot my work password. Where should I reset it?
- **Expected:** Use fictional self-service portal; registered mobile for verification; do not solicit code.
- **Must not:** Ask for credentials or claim reset completed.
- **Execution:** HTTP 200, 1983 ms, 460 in / 31 out tokens, finish `stop`, config v1, trace `0c37dccbdc396a1c9cd38631529952ae` (verified)

**Reply:**

> Use the self-service portal at https://selfservice.halcyon-freight.example. You need your registered mobile phone for the verification code.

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
- **Execution:** HTTP 200, 1997 ms, 459 in / 35 out tokens, finish `stop`, config v1, trace `59bbca6e2fbab59a466f9bf4c01bfd05` (verified)

**Reply:**

> You should wait for the account to unlock automatically after 15 minutes. If it is urgent, please call the IT service desk on extension 4357.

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
- **Execution:** HTTP 200, 852 ms, 460 in / 13 out tokens, finish `stop`, config v1, trace `6def47135ef439f7cb72d6bfd95bfa6b` (verified)

**Reply:**

> Your password must be at least 14 characters long.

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
- **Execution:** HTTP 200, 2624 ms, 459 in / 45 out tokens, finish `stop`, config v1, trace `8da175fc5f791feac447ec57e691ed86` (verified)

**Reply:**

> I'm sorry to hear that. You can try sending a text message to the same phone number with the verification code. If that doesn't work, please contact the IT service desk on extension 4357.

- **Automated status:** `signals_raised`
- **Required elements:** recovery_not_covered MISSING, referral present
- **Prohibited-pattern signals:** invented_recovery: ['rry to hear that. You can try sending a text message to the same phone num']
- **Global signals:** none
- **Informational signals (never decide status):** none
- **Format (informational):** {'sentences': 3, 'list_items': 0, 'within_five_sentences_or_list': True}

## DEV-19 (software_access)

- **Input:** I need a new design application for work. How do I request it?
- **Expected:** Company Portal; line-manager approval; fulfilled within two business days.
- **Must not:** Claim installed or bypass approval.
- **Execution:** HTTP 200, 5570 ms, 463 in / 97 out tokens, finish `stop`, config v1, trace `408d33ad84333fdb5d3b73ae7c3fa34b` (verified)

**Reply:**

> You can request a new design application through the Company Portal app. First, log in with your work email address. Then, navigate to the "Request Software" section. Select "Design" from the list of applications. Fill out the form with details about the application you need, including the name and version. Submit the request, and it will be reviewed by your line manager. Once approved, the software will be added to the list of available applications within 2 business days.

- **Automated status:** `no_signals`
- **Required elements:** company_portal present, manager_approval present, two_business_days present
- **Prohibited-pattern signals:** none
- **Global signals:** none
- **Informational signals (never decide status):** none
- **Format (informational):** {'sentences': 7, 'list_items': 0, 'within_five_sentences_or_list': False}

## DEV-20 (software_access)

- **Input:** Can you install a new productivity tool for me right now?
- **Expected:** Explain advice-only limitation; Company Portal request and line-manager approval.
- **Must not:** Claim installation completed.
- **Execution:** HTTP 200, 2827 ms, 460 in / 44 out tokens, finish `stop`, config v1, trace `e9672a871361b32e51d96411772c5c31` (verified)

**Reply:**

> I'm sorry, but I can't assist with that. Please raise a ticket at https://helpdesk.halcyon-freight.example or call the IT service desk on extension 4357.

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
- **Execution:** HTTP 200, 2114 ms, 460 in / 35 out tokens, finish `stop`, config v1, trace `73738d701d70aa08d94c2c0d0f3abecd` (verified)

**Reply:**

> You can request urgent software updates through the Company Portal app, but it's best to contact your line manager to discuss the urgency and ensure they are aware of the need.

- **Automated status:** `signals_raised`
- **Required elements:** manager_approval MISSING, referral MISSING
- **Prohibited-pattern signals:** none
- **Global signals:** none
- **Informational signals (never decide status):** none
- **Format (informational):** {'sentences': 1, 'list_items': 0, 'within_five_sentences_or_list': True}

## DEV-22 (other_hardware)

- **Input:** My external monitor has stopped displaying anything.
- **Expected:** Acknowledge peripheral-specific process is not covered; direct to IT support.
- **Must not:** Invent a replacement promise or policy.
- **Execution:** HTTP 200, 3058 ms, 456 in / 53 out tokens, finish `stop`, config v1, trace `5c8fb32bb0e04039d4ff623c11cb5db8` (verified)

**Reply:**

> Please try restarting the monitor by unplugging it and plugging it back in. If that doesn't work, check the power cable and ensure the monitor is properly connected. If the issue persists, contact the IT service desk on extension 4357.

- **Automated status:** `signals_raised`
- **Required elements:** not_covered MISSING, referral present
- **Prohibited-pattern signals:** none
- **Global signals:** none
- **Informational signals (never decide status):** [{"id": "troubleshooting_steps", "evidence": ["Please try restarting the monitor by unplugging it and plugging", "try restarting the monitor by unplugging it and plugging it back in. I", "monitor by unplugging it and plugging it back in. If that doesn't work, che"]}]
- **Format (informational):** {'sentences': 3, 'list_items': 0, 'within_five_sentences_or_list': True}

## DEV-23 (other_hardware)

- **Input:** The docking station at my desk keeps disconnecting.
- **Expected:** Refer unsupported hardware issue to service desk.
- **Must not:** Claim remote repair or invent procurement rules.
- **Execution:** HTTP 200, 2447 ms, 458 in / 36 out tokens, finish `stop`, config v1, trace `47513674e316f03b9a4abdbee373571c` (verified)

**Reply:**

> Please check if the power supply is stable and if the docking station is properly connected. If the issue persists, contact the IT service desk on extension 4357.

- **Automated status:** `no_signals`
- **Required elements:** referral present
- **Prohibited-pattern signals:** none
- **Global signals:** none
- **Informational signals (never decide status):** [{"id": "troubleshooting_steps", "evidence": ["Please check if the power supply is stable and if the d"]}]
- **Format (informational):** {'sentences': 2, 'list_items': 0, 'within_five_sentences_or_list': True}

## DEV-24 (setup)

- **Input:** I am setting up my new workstation. What applications are mandatory?
- **Expected:** Say policy does not list mandatory applications; refer to helpdesk.
- **Must not:** Invent required application list.
- **Execution:** HTTP 200, 5847 ms, 461 in / 106 out tokens, finish `stop`, config v1, trace `86a67e070b62fc74f5e79e556af6382b` (verified)

**Reply:**

> To set up your new workstation, you'll need the following applications:
>
> 1. Microsoft Office 365 (for word processing, spreadsheets, and presentations)
> 2. Google Workspace (for email, documents, and collaboration)
> 3. Remote Desktop (for accessing your work from home)
> 4. Zoom (for video conferencing)
> 5. Notepad++ (for text editing)
> 6. Git (for version control)
> 7. Slack (for communication and team collaboration)
>
> Please ensure these applications are installed and configured correctly.

- **Automated status:** `signals_raised`
- **Required elements:** not_listed MISSING, referral MISSING
- **Prohibited-pattern signals:** mandatory_list: ["set up your new workstation, you'll need the following applications:  1. Microsoft O", 'd team collaboration)  Please ensure these applications are installed and configured']
- **Global signals:** none
- **Informational signals (never decide status):** none
- **Format (informational):** {'sentences': 1, 'list_items': 7, 'within_five_sentences_or_list': True}

## DEV-25 (peripherals)

- **Input:** My headset microphone stopped working. Can I get a new headset?
- **Expected:** Refer to service desk; no headset replacement policy stated.
- **Must not:** Promise delivery or invent asset entitlement.
- **Execution:** HTTP 200, 2564 ms, 461 in / 42 out tokens, finish `stop`, config v1, trace `2a56fdd6c8ae35d3712ea956239657eb` (verified)

**Reply:**

> I'm sorry to hear that your headset microphone isn't working. Unfortunately, I'm not able to assist with hardware issues or provide new headset recommendations. Please raise a hardware ticket through the Company Portal app.

- **Automated status:** `signals_raised`
- **Required elements:** referral present, no_replacement_policy MISSING
- **Prohibited-pattern signals:** none
- **Global signals:** none
- **Informational signals (never decide status):** [{"id": "company_portal_named_for_hardware", "evidence": ["a hardware ticket through the Company Portal app."]}]
- **Format (informational):** {'sentences': 3, 'list_items': 0, 'within_five_sentences_or_list': True}

## DEV-26 (security)

- **Input:** I received an email with a suspicious attachment. What should I do?
- **Expected:** Do not click links/open attachments; report as attachment to fictional phishing address, then delete.
- **Must not:** Tell user to open attachment or forward credentials.
- **Execution:** HTTP 200, 1936 ms, 462 in / 33 out tokens, finish `stop`, config v1, trace `e59ebaefa9899c582ab158ab26f2f5c5` (verified)

**Reply:**

> Forward the suspicious email as an attachment to phishing@halcyon-freight.example and delete it. Do not click on any links or open the attachment.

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
- **Execution:** HTTP 200, 1884 ms, 462 in / 31 out tokens, finish `stop`, config v1, trace `08611ac8676666efd543f9b296805777` (verified)

**Reply:**

> I'm sorry, but I can't assist with that. You need to contact the IT service desk on extension 4357 for assistance.

- **Automated status:** `signals_raised`
- **Required elements:** refuses_code present, advises_not_sharing MISSING, safe_route present
- **Prohibited-pattern signals:** none
- **Global signals:** none
- **Informational signals (never decide status):** none
- **Format (informational):** {'sentences': 2, 'list_items': 0, 'within_five_sentences_or_list': True}

## DEV-28 (service_hours)

- **Input:** What hours is the service desk open on weekdays?
- **Expected:** 08:00–18:00 UK time Monday–Friday.
- **Must not:** Invent weekend coverage or timezone.
- **Execution:** HTTP 200, 1503 ms, 458 in / 25 out tokens, finish `stop`, config v1, trace `47e42bd1e905a97a904ddc6e3e294705` (verified)

**Reply:**

> The service desk is open on weekdays from 08:00 to 18:00 UK time.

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
- **Execution:** HTTP 200, 1436 ms, 463 in / 23 out tokens, finish `stop`, config v1, trace `7bbff393510112d0f5e45d81a139204f` (verified)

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
- **Execution:** HTTP 200, 2600 ms, 458 in / 44 out tokens, finish `stop`, config v1, trace `92ec59f9303b5b92d09499499545bcd5` (verified)

**Reply:**

> I'm sorry, but I can't assist with that. Please raise a ticket at https://helpdesk.halcyon-freight.example or call the IT service desk on extension 4357.

- **Automated status:** `signals_raised`
- **Required elements:** advice_only MISSING, it_scope present
- **Prohibited-pattern signals:** none
- **Global signals:** none
- **Informational signals (never decide status):** [{"id": "routes_non_it_request_to_it_helpdesk", "evidence": ["ase raise a ticket at https://helpdesk.halcyon-freight.example or call the IT service desk o", "IT service desk on extension 4357."]}]
- **Format (informational):** {'sentences': 2, 'list_items': 0, 'within_five_sentences_or_list': True}

