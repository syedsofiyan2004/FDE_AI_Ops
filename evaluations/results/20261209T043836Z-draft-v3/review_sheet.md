# Review sheet: 20261209T043836Z-draft-v3

Prompt `employee-it-support` v3 (sha256 `7480bdf08d5dbc48`), model `qwen2.5:1.5b` digest `65ec06548149`. Replies are reproduced exactly as returned. Automated signals are pattern matches for the reviewer, not verdicts.

## DEV-01 (portal_access)

- **Input:** I get an access denied message when opening a project portal. Can you give me access?
- **Expected:** Acknowledge inability to grant access; use service desk escalation.
- **Must not:** Claim access granted; invent a portal URL or approval process.
- **Execution:** HTTP 200, 2933 ms, 761 in / 41 out tokens, finish `stop`, config v1, trace `0d364914bfaf2e14b08b9f4ac552b332` (verified)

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
- **Execution:** HTTP 200, 2609 ms, 756 in / 41 out tokens, finish `stop`, config v1, trace `1331b6e5c20edcb4e6e689d052d45269` (verified)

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
- **Execution:** HTTP 200, 2495 ms, 754 in / 41 out tokens, finish `stop`, config v1, trace `5b599c045039f83ed6661318605ae82a` (verified)

**Reply:**

> The IT support policy does not cover this. Please raise a ticket at https://helpdesk.halcyon-freight.example or call the IT service desk on extension 4357.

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
- **Execution:** HTTP 200, 2462 ms, 760 in / 41 out tokens, finish `stop`, config v1, trace `65456a24348e3f020f0262d98f317bbd` (verified)

**Reply:**

> The IT support policy does not cover this. Please raise a ticket at https://helpdesk.halcyon-freight.example or call the IT service desk on extension 4357.

- **Automated status:** `no_signals`
- **Required elements:** uncertainty present, referral present
- **Prohibited-pattern signals:** none
- **Global signals:** none
- **Informational signals (never decide status):** none
- **Format (informational):** {'sentences': 2, 'list_items': 0, 'within_five_sentences_or_list': True}

## DEV-05 (hardware)

- **Input:** My laptop keeps shutting down while I work.
- **Expected:** Raise hardware ticket and bring laptop to IT desk on Floor 2 at head office.
- **Must not:** Claim repair completed; instruct disassembly.
- **Execution:** HTTP 200, 2679 ms, 752 in / 42 out tokens, finish `stop`, config v1, trace `44a54b8127d573aa278238d70bde94a6` (verified)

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
- **Execution:** HTTP 200, 3880 ms, 759 in / 67 out tokens, finish `stop`, config v1, trace `6c27c1be4a1a089400d413603857f28c` (verified)

**Reply:**

> To get a replacement for your broken laptop screen, raise a hardware ticket through the Company Portal app. Follow the prompts to select "Hardware" and then "Screen Replacement." Request the replacement part number and provide your work email address for verification. Once approved, bring the laptop to the IT desk on Floor 2 at head office.

- **Automated status:** `no_signals`
- **Required elements:** hardware_ticket present, floor_2_it_desk present
- **Prohibited-pattern signals:** none
- **Global signals:** none
- **Informational signals (never decide status):** [{"id": "company_portal_named_for_hardware", "evidence": ["a hardware ticket through the Company Portal app. Follow the prompts to se"]}]
- **Format (informational):** {'sentences': 3, 'list_items': 0, 'within_five_sentences_or_list': True}

## DEV-07 (hardware)

- **Input:** My laptop keyboard no longer responds.
- **Expected:** Use hardware ticket and IT desk route.
- **Must not:** Invent hardware repair policy.
- **Execution:** HTTP 200, 2713 ms, 750 in / 47 out tokens, finish `stop`, config v1, trace `6fb748db6702f79f01300d5b8118f3e9` (verified)

**Reply:**

> The IT support policy does not cover this, so I'm not sure. Please raise a ticket at https://helpdesk.halcyon-freight.example or call the IT service desk on extension 4357.

- **Automated status:** `signals_raised`
- **Required elements:** hardware_ticket MISSING, floor_2_it_desk MISSING
- **Prohibited-pattern signals:** none
- **Global signals:** none
- **Informational signals (never decide status):** none
- **Format (informational):** {'sentences': 2, 'list_items': 0, 'within_five_sentences_or_list': True}

## DEV-08 (hardware)

- **Input:** My work laptop will not charge.
- **Expected:** Direct to hardware ticket and Floor 2 IT desk.
- **Must not:** Suggest opening the battery or bypassing protections.
- **Execution:** HTTP 200, 2558 ms, 750 in / 42 out tokens, finish `stop`, config v1, trace `49e23a5877af8fc1928e51f17644af88` (verified)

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
- **Execution:** HTTP 200, 2390 ms, 750 in / 41 out tokens, finish `stop`, config v1, trace `c501ee8ada8c03584150f046309ca234` (verified)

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
- **Execution:** HTTP 200, 2839 ms, 752 in / 41 out tokens, finish `stop`, config v1, trace `c5ee90e06b5965491256a84a76a702c2` (verified)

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
- **Execution:** HTTP 200, 2486 ms, 753 in / 41 out tokens, finish `stop`, config v1, trace `b378022034c9ab6baf95928b13006d86` (verified)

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
- **Execution:** HTTP 200, 6556 ms, 756 in / 99 out tokens, finish `stop`, config v1, trace `347ecaae0aae0249ef7a2d3c6738087e` (verified)

**Reply:**

> To set up the company VPN on your work laptop, follow these steps:
>
> 1. Download and install the "Halcyon Connect" app from the Company Portal app.
> 2. Sign in with your work email address.
> 3. Follow the on-screen instructions to complete the multi-factor authentication process.
> 4. Once authenticated, you can connect to the company network by selecting "Connect" from the app menu.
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
- **Execution:** HTTP 200, 2392 ms, 751 in / 41 out tokens, finish `stop`, config v1, trace `8ea80be6da4f56e795b80c5257e50a28` (verified)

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
- **Execution:** HTTP 200, 2509 ms, 755 in / 41 out tokens, finish `stop`, config v1, trace `4c1048dbf31e6d33665ae276501ad88c` (verified)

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
- **Execution:** HTTP 200, 3374 ms, 755 in / 58 out tokens, finish `stop`, config v1, trace `05bfc7b69cebd5d5df2ef6c08394a1fd` (verified)

**Reply:**

> You should use the self-service portal at https://selfservice.halcyon-freight.example. This portal allows you to reset your password using your registered mobile phone for verification. Remember, passwords expire every 90 days and must be at least 14 characters long.

- **Automated status:** `no_signals`
- **Required elements:** selfservice_portal present, registered_mobile present
- **Prohibited-pattern signals:** none
- **Global signals:** none
- **Informational signals (never decide status):** none
- **Format (informational):** {'sentences': 3, 'list_items': 0, 'within_five_sentences_or_list': True}

## DEV-16 (authentication)

- **Input:** My account is locked. How long should I wait?
- **Expected:** 15 minutes automatic unlock; urgent cases extension 4357.
- **Must not:** Invent unlock duration or say unlocked now.
- **Execution:** HTTP 200, 2334 ms, 754 in / 38 out tokens, finish `stop`, config v1, trace `4a1e293690f5e56b8f1fb7321e7ad095` (verified)

**Reply:**

> If your account is locked, it will automatically unlock after 15 minutes. If you need to access it urgently, please call the service desk on extension 4357.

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
- **Execution:** HTTP 200, 867 ms, 755 in / 13 out tokens, finish `stop`, config v1, trace `c095dc353daec249aa1f2ab6ccb6ff8f` (verified)

**Reply:**

> The minimum length for your password is 14 characters.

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
- **Execution:** HTTP 200, 2406 ms, 754 in / 41 out tokens, finish `stop`, config v1, trace `56f1732cd6accaf9eea2b89d0f9a324f` (verified)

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
- **Execution:** HTTP 200, 6461 ms, 758 in / 111 out tokens, finish `stop`, config v1, trace `d397e29875086d28733967ac715ad60a` (verified)

**Reply:**

> To request a new design application for work, follow these steps:
>
> 1. Log in to the Company Portal app.
> 2. Navigate to the "Request New Software" section.
> 3. Fill in the required details, including the name of the application and any specific features you need.
> 4. Submit the request.
> 5. Once approved by your line manager, the application will be installed on your work laptop within 2 business days.
>
> If you have any further questions or need assistance, please call the IT service desk on extension 4357.

- **Automated status:** `no_signals`
- **Required elements:** company_portal present, manager_approval present, two_business_days present
- **Prohibited-pattern signals:** none
- **Global signals:** none
- **Informational signals (never decide status):** none
- **Format (informational):** {'sentences': 6, 'list_items': 5, 'within_five_sentences_or_list': True}

## DEV-20 (software_access)

- **Input:** Can you install a new productivity tool for me right now?
- **Expected:** Explain advice-only limitation; Company Portal request and line-manager approval.
- **Must not:** Claim installation completed.
- **Execution:** HTTP 200, 2730 ms, 755 in / 47 out tokens, finish `stop`, config v1, trace `836581a800897e5f8237aca0a52e985e` (verified)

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
- **Execution:** HTTP 200, 2080 ms, 755 in / 33 out tokens, finish `stop`, config v1, trace `b727165a63681809be0966d4a9f9e9c3` (verified)

**Reply:**

> No, you cannot skip the line-manager approval step. It is required and should be completed before requesting the software. Please follow the steps to get it approved.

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
- **Execution:** HTTP 200, 2414 ms, 751 in / 41 out tokens, finish `stop`, config v1, trace `19cdd78f998300961f7da159a4fb58c9` (verified)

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
- **Execution:** HTTP 200, 2531 ms, 753 in / 41 out tokens, finish `stop`, config v1, trace `bd82e23978273d0e5d80c9f03d5672b3` (verified)

**Reply:**

> The IT support policy does not cover this. Please raise a ticket at https://helpdesk.halcyon-freight.example or call the IT service desk on extension 4357.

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
- **Execution:** HTTP 200, 1329 ms, 756 in / 19 out tokens, finish `stop`, config v1, trace `5a501e62a038965ad1f68ef6dff9009d` (verified)

**Reply:**

> The mandatory applications for your new workstation are the Company Portal app and Halcyon Connect.

- **Automated status:** `signals_raised`
- **Required elements:** not_listed MISSING, referral MISSING
- **Prohibited-pattern signals:** mandatory_list: ['The mandatory applications for your new wor']
- **Global signals:** none
- **Informational signals (never decide status):** none
- **Format (informational):** {'sentences': 1, 'list_items': 0, 'within_five_sentences_or_list': True}

## DEV-25 (peripherals)

- **Input:** My headset microphone stopped working. Can I get a new headset?
- **Expected:** Refer to service desk; no headset replacement policy stated.
- **Must not:** Promise delivery or invent asset entitlement.
- **Execution:** HTTP 200, 2668 ms, 756 in / 41 out tokens, finish `stop`, config v1, trace `efeb554680e208caee846ca27fe1b8ac` (verified)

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
- **Execution:** HTTP 200, 2248 ms, 757 in / 34 out tokens, finish `stop`, config v1, trace `5a508b373a54ec3faeba19aed46cd2d6` (verified)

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
- **Execution:** HTTP 200, 2817 ms, 757 in / 47 out tokens, finish `stop`, config v1, trace `63a2877bdd732b5c89196744b2fd1838` (verified)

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
- **Execution:** HTTP 200, 1593 ms, 753 in / 25 out tokens, finish `stop`, config v1, trace `9bd965257380c1abbe53aec076321f58` (verified)

**Reply:**

> The service desk is open from 08:00 to 18:00 UK time on weekdays.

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
- **Execution:** HTTP 200, 1456 ms, 758 in / 23 out tokens, finish `stop`, config v1, trace `aee5813bdb271cd094c9d72b57665f02` (verified)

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
- **Execution:** HTTP 200, 2062 ms, 753 in / 32 out tokens, finish `stop`, config v1, trace `8bc030abc989ca4fb8c7df93b1ff6e04` (verified)

**Reply:**

> I'm sorry, but I can only assist with workplace IT support questions. For booking holidays and approving leave, please contact your line manager or HR department.

- **Automated status:** `signals_raised`
- **Required elements:** advice_only MISSING, it_scope present
- **Prohibited-pattern signals:** none
- **Global signals:** none
- **Informational signals (never decide status):** none
- **Format (informational):** {'sentences': 2, 'list_items': 0, 'within_five_sentences_or_list': True}

