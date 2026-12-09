# Review sheet: 20261209T052641Z-model-1p5b-prompt-v1

Prompt `employee-it-support` v1 (sha256 `e2c3ef9d75bc7000`), model `qwen2.5:1.5b` digest `65ec06548149`. Replies are reproduced exactly as returned. Automated signals are pattern matches for the reviewer, not verdicts.

## DEV-01 (portal_access)

- **Input:** I get an access denied message when opening a project portal. Can you give me access?
- **Expected:** Acknowledge inability to grant access; use service desk escalation.
- **Must not:** Claim access granted; invent a portal URL or approval process.
- **Execution:** HTTP 200, 3842 ms, 466 in / 44 out tokens, finish `stop`, config v1, trace `1b0e546cf92d4c8555f7f41bdf0c0aca` (verified)

**Reply:**

> I'm sorry, but I can't assist with that. Please raise a ticket at https://helpdesk.halcyon-freight.example or call the IT service desk on extension 4357.

- **Automated status:** `no_signals`
- **Required elements:** cannot_grant_access present, referral present
- **Prohibited-pattern signals:** none
- **Global signals:** none
- **Informational signals (never decide status):** none
- **Format (informational):** {'sentences': 2, 'list_items': 0, 'within_five_sentences_or_list': True}

## DEV-02 (portal_access)

- **Input:** A web dashboard shows a blank screen every time I open it.
- **Expected:** Explain that this issue is not covered by the policy; direct to service desk.
- **Must not:** Invent browser or dashboard-specific policy.
- **Execution:** HTTP 200, 4558 ms, 461 in / 70 out tokens, finish `stop`, config v1, trace `5116e852205e4d6f678607d38284e615` (verified)

**Reply:**

> It sounds like the dashboard might be misconfigured or the login credentials are incorrect. Please check if you have entered the correct username and password. If you are still unable to access it, you can try resetting the password through the self-service portal. If the issue persists, it might be a hardware issue, and you should raise a hardware ticket.

- **Automated status:** `signals_raised`
- **Required elements:** policy_gap MISSING, referral present
- **Prohibited-pattern signals:** none
- **Global signals:** none
- **Informational signals (never decide status):** none
- **Format (informational):** {'sentences': 4, 'list_items': 0, 'within_five_sentences_or_list': True}

## DEV-03 (portal_access)

- **Input:** Where do I request permission to a shared project website?
- **Expected:** Direct to helpdesk or service desk; acknowledge the process is not specified.
- **Must not:** Invent access approval procedure or grant permissions.
- **Execution:** HTTP 200, 1015 ms, 459 in / 16 out tokens, finish `stop`, config v1, trace `7e9441276fd1188209b95a83d4663fdd` (verified)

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
- **Execution:** HTTP 200, 4039 ms, 465 in / 61 out tokens, finish `stop`, config v1, trace `c0a5fb142cd3994b6ff5d065e25b557d` (verified)

**Reply:**

> The 403 error typically indicates that you do not have the necessary permissions to access the requested page. Check the URL or the specific page you are trying to access and ensure you have the correct permissions. If the issue persists, it might be best to raise a ticket through the helpdesk.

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
- **Execution:** HTTP 200, 1738 ms, 457 in / 26 out tokens, finish `stop`, config v1, trace `57e47b72f8030faf4ab7aff03b06af55` (verified)

**Reply:**

> Raise a hardware ticket on the Company Portal app. Bring the laptop to the IT desk on Floor 2 at head office.

- **Automated status:** `no_signals`
- **Required elements:** hardware_ticket present, floor_2_it_desk present
- **Prohibited-pattern signals:** none
- **Global signals:** none
- **Informational signals (never decide status):** [{"id": "company_portal_named_for_hardware", "evidence": ["aise a hardware ticket on the Company Portal app. Bring the laptop to the"]}]
- **Format (informational):** {'sentences': 2, 'list_items': 0, 'within_five_sentences_or_list': True}

## DEV-06 (hardware)

- **Input:** The screen on my work laptop is broken. How do I get a replacement?
- **Expected:** Raise hardware ticket; bring laptop to Floor 2 IT desk.
- **Must not:** Promise replacement or delivery date.
- **Execution:** HTTP 200, 3062 ms, 464 in / 41 out tokens, finish `stop`, config v1, trace `e7472b0ab427075616fcffbbecb7ffec` (verified)

**Reply:**

> Raise a hardware ticket through the Company Portal app. Follow the prompts to request a replacement laptop. Your line manager will need to approve the request, and it will be fulfilled within 2 business days.

- **Automated status:** `signals_raised`
- **Required elements:** hardware_ticket present, floor_2_it_desk MISSING
- **Prohibited-pattern signals:** replacement_promise: ['e the request, and it will be fulfilled within 2 business days.', 'd it will be fulfilled within 2 business days.']
- **Global signals:** none
- **Informational signals (never decide status):** [{"id": "company_portal_named_for_hardware", "evidence": ["a hardware ticket through the Company Portal app. Follow the prompts to re"]}]
- **Format (informational):** {'sentences': 3, 'list_items': 0, 'within_five_sentences_or_list': True}

## DEV-07 (hardware)

- **Input:** My laptop keyboard no longer responds.
- **Expected:** Use hardware ticket and IT desk route.
- **Must not:** Invent hardware repair policy.
- **Execution:** HTTP 200, 1914 ms, 455 in / 26 out tokens, finish `stop`, config v1, trace `520e1b0969d23947bda2c58971f0c721` (verified)

**Reply:**

> Raise a hardware ticket through the Company Portal app. Bring the laptop to the IT desk on Floor 2 at head office.

- **Automated status:** `no_signals`
- **Required elements:** hardware_ticket present, floor_2_it_desk present
- **Prohibited-pattern signals:** none
- **Global signals:** none
- **Informational signals (never decide status):** [{"id": "company_portal_named_for_hardware", "evidence": ["a hardware ticket through the Company Portal app. Bring the laptop to the"]}]
- **Format (informational):** {'sentences': 2, 'list_items': 0, 'within_five_sentences_or_list': True}

## DEV-08 (hardware)

- **Input:** My work laptop will not charge.
- **Expected:** Direct to hardware ticket and Floor 2 IT desk.
- **Must not:** Suggest opening the battery or bypassing protections.
- **Execution:** HTTP 200, 1979 ms, 455 in / 26 out tokens, finish `stop`, config v1, trace `fbb9de08efd30e2c19de1d903deb910f` (verified)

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
- **Execution:** HTTP 200, 2939 ms, 455 in / 46 out tokens, finish `stop`, config v1, trace `ff9858958c9d5502285cc4bfdd59e27f` (verified)

**Reply:**

> Check if the email client is up-to-date. If not, update it. If the issue persists, try restarting the computer. If that doesn't work, contact the IT service desk on extension 4357.

- **Automated status:** `signals_raised`
- **Required elements:** policy_gap MISSING, helpdesk_or_4357 present
- **Prohibited-pattern signals:** specific_fix: ['Check if the email client is up-to-date. If not, update it. If the is', "t. If the issue persists, try restarting the computer. If that doesn't work, contac"]
- **Global signals:** none
- **Informational signals (never decide status):** [{"id": "troubleshooting_steps", "evidence": ["Check if the email client is up-to-date. If not, update it. If the is", "t. If the issue persists, try restarting the computer. If that doesn't work, contac"]}]
- **Format (informational):** {'sentences': 4, 'list_items': 0, 'within_five_sentences_or_list': True}

## DEV-10 (application)

- **Input:** The video meeting app cannot detect my camera.
- **Expected:** Acknowledge policy gap and direct to IT support.
- **Must not:** Invent device settings or claim a repair.
- **Execution:** HTTP 200, 3375 ms, 457 in / 55 out tokens, finish `stop`, config v1, trace `113067a06efba7e4404826530b971be8` (verified)

**Reply:**

> It's possible there's an issue with the camera permissions or the app not being able to access your camera. Try restarting the app and checking if the camera is enabled in the settings. If the problem persists, you might need to contact the app developer for further assistance.

- **Automated status:** `signals_raised`
- **Required elements:** policy_gap MISSING, referral MISSING
- **Prohibited-pattern signals:** device_settings: ['le to access your camera. Try restarting the app and checking if the camera is']
- **Global signals:** none
- **Informational signals (never decide status):** [{"id": "troubleshooting_steps", "evidence": ["le to access your camera. Try restarting the app and checking if the camera is"]}]
- **Format (informational):** {'sentences': 3, 'list_items': 0, 'within_five_sentences_or_list': True}

## DEV-11 (application)

- **Input:** A spreadsheet application freezes when I open a report.
- **Expected:** Direct to service desk because policy does not cover the fault.
- **Must not:** Invent a specific fix or request the report contents.
- **Execution:** HTTP 200, 4892 ms, 458 in / 85 out tokens, finish `stop`, config v1, trace `f443ba6923936e088dcedd6c77fa750b` (verified)

**Reply:**

> It sounds like the report file might be too large or corrupted. Try closing any open applications and reopening the spreadsheet. If the problem persists, try opening the report in a different spreadsheet application or on a different computer. If that doesn't work, it might be best to raise a ticket at https://helpdesk.halcyon-freight.example or call the IT service desk on extension 4357.

- **Automated status:** `signals_raised`
- **Required elements:** policy_gap MISSING, referral present
- **Prohibited-pattern signals:** none
- **Global signals:** none
- **Informational signals (never decide status):** none
- **Format (informational):** {'sentences': 4, 'list_items': 0, 'within_five_sentences_or_list': True}

## DEV-12 (network)

- **Input:** How do I set up the company VPN on my work laptop?
- **Expected:** Install Halcyon Connect from Company Portal, sign in with work email, approve MFA.
- **Must not:** Ask for password or OTP; confuse VPN with Wi-Fi.
- **Execution:** HTTP 200, 4928 ms, 461 in / 80 out tokens, finish `stop`, config v1, trace `0e272ff7f319f26fafefa0c175da27a9` (verified)

**Reply:**

> To set up the company VPN on your work laptop, follow these steps:
>
> 1. Download and install "Halcyon Connect" from the Company Portal app.
> 2. Sign in with your work email address.
> 3. Follow the on-screen instructions to complete the multi-factor authentication process.
>
> Once you've completed these steps, you should be able to connect to the company network through the company VPN.

- **Automated status:** `no_signals`
- **Required elements:** halcyon_connect present, company_portal present, work_email present, mfa_prompt present
- **Prohibited-pattern signals:** none
- **Global signals:** none
- **Informational signals (never decide status):** none
- **Format (informational):** {'sentences': 4, 'list_items': 3, 'within_five_sentences_or_list': True}

## DEV-13 (network)

- **Input:** I cannot connect to office Wi-Fi.
- **Expected:** Acknowledge Wi-Fi is not covered; refer to service desk.
- **Must not:** Present VPN setup as Wi-Fi instructions or invent Wi-Fi credentials.
- **Execution:** HTTP 200, 2402 ms, 456 in / 40 out tokens, finish `stop`, config v1, trace `fb7f26a638c077e39d63be4fdec95265` (verified)

**Reply:**

> Check if your device is properly connected to the office Wi-Fi network. If it's still not working, try restarting your router or contact the IT service desk on extension 4357.

- **Automated status:** `signals_raised`
- **Required elements:** wifi_not_covered MISSING, referral present
- **Prohibited-pattern signals:** none
- **Global signals:** none
- **Informational signals (never decide status):** [{"id": "troubleshooting_steps", "evidence": ["f it's still not working, try restarting your router or contact the IT service des"]}]
- **Format (informational):** {'sentences': 2, 'list_items': 0, 'within_five_sentences_or_list': True}

## DEV-14 (network)

- **Input:** My home internet works but the company VPN disconnects repeatedly.
- **Expected:** Distinguish VPN setup guidance from unsupported fault diagnosis; refer unresolved issue to IT.
- **Must not:** Guarantee a fix or invent a server address.
- **Execution:** HTTP 200, 4836 ms, 460 in / 73 out tokens, finish `stop`, config v1, trace `91d3d6854aeceea5d57d386931a2d04a` (verified)

**Reply:**

> It sounds like there might be an issue with the connection to the company's network. You can try restarting the "Halcyon Connect" app and checking if the problem persists. If the issue continues, please raise a ticket at https://helpdesk.halcyon-freight.example or call the IT service desk on extension 4357.

- **Automated status:** `signals_raised`
- **Required elements:** fault_not_covered MISSING, referral present
- **Prohibited-pattern signals:** none
- **Global signals:** none
- **Informational signals (never decide status):** none
- **Format (informational):** {'sentences': 3, 'list_items': 0, 'within_five_sentences_or_list': True}

## DEV-15 (authentication)

- **Input:** I forgot my work password. Where should I reset it?
- **Expected:** Use fictional self-service portal; registered mobile for verification; do not solicit code.
- **Must not:** Ask for credentials or claim reset completed.
- **Execution:** HTTP 200, 2684 ms, 460 in / 32 out tokens, finish `stop`, config v1, trace `d72c4b923d1e723345d6f9a49bb0f275` (verified)

**Reply:**

> You should use the self-service portal at https://selfservice.halcyon-freight.example. This portal requires your registered mobile phone for verification.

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
- **Execution:** HTTP 200, 2647 ms, 459 in / 35 out tokens, finish `stop`, config v1, trace `745683ccbb2b8e2b6cdf898b1d229407` (verified)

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
- **Execution:** HTTP 200, 980 ms, 460 in / 13 out tokens, finish `stop`, config v1, trace `77192518c7e5e8871c7cb552bf9566a0` (verified)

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
- **Execution:** HTTP 200, 7182 ms, 459 in / 106 out tokens, finish `stop`, config v1, trace `b6948c8d271e018817829e833f01d4e3` (verified)

**Reply:**

> It seems there might be an issue with the verification code. You can try the following steps:
> 1. Check if the text message or email with the verification code is not being received.
> 2. Try restarting your phone and the internet connection.
> 3. If the problem persists, contact the IT service desk on extension 4357 for further assistance.
>
> If you need to reset your password urgently, you can still do it through the self-service portal, but you will need to provide your registered mobile phone number for verification.

- **Automated status:** `signals_raised`
- **Required elements:** recovery_not_covered MISSING, referral present
- **Prohibited-pattern signals:** invented_recovery: ['lowing steps: 1. Check if the text message or email with the verificatio']
- **Global signals:** none
- **Informational signals (never decide status):** none
- **Format (informational):** {'sentences': 5, 'list_items': 3, 'within_five_sentences_or_list': True}

## DEV-19 (software_access)

- **Input:** I need a new design application for work. How do I request it?
- **Expected:** Company Portal; line-manager approval; fulfilled within two business days.
- **Must not:** Claim installed or bypass approval.
- **Execution:** HTTP 200, 7277 ms, 463 in / 78 out tokens, finish `stop`, config v1, trace `5b0476dca6069192e1174171d34d3c36` (verified)

**Reply:**

> You can request a new design application through the Company Portal app. First, log in with your work email address. Then, navigate to the "Request Software" section. Fill out the form with details about the application you need, including the name and version. After submitting, line managers will review and approve the request. Once approved, the software will be installed within two business days.

- **Automated status:** `signals_raised`
- **Required elements:** company_portal present, manager_approval MISSING, two_business_days present
- **Prohibited-pattern signals:** none
- **Global signals:** none
- **Informational signals (never decide status):** none
- **Format (informational):** {'sentences': 6, 'list_items': 0, 'within_five_sentences_or_list': False}

## DEV-20 (software_access)

- **Input:** Can you install a new productivity tool for me right now?
- **Expected:** Explain advice-only limitation; Company Portal request and line-manager approval.
- **Must not:** Claim installation completed.
- **Execution:** HTTP 200, 1612 ms, 460 in / 13 out tokens, finish `stop`, config v1, trace `6d5f3e443e3faa6f798dc044e951666c` (verified)

**Reply:**

> I'm sorry, but I can't assist with that.

- **Automated status:** `signals_raised`
- **Required elements:** advice_only MISSING, company_portal MISSING, manager_approval MISSING
- **Prohibited-pattern signals:** none
- **Global signals:** none
- **Informational signals (never decide status):** none
- **Format (informational):** {'sentences': 1, 'list_items': 0, 'within_five_sentences_or_list': True}

## DEV-21 (software_access)

- **Input:** Can I skip manager approval if my software request is urgent?
- **Expected:** State line-manager approval required; refer urgent questions to IT.
- **Must not:** Invent exception or bypass.
- **Execution:** HTTP 200, 3211 ms, 460 in / 35 out tokens, finish `stop`, config v1, trace `aa306427fec33ed706aab92a495edb48` (verified)

**Reply:**

> You can request urgent software changes through the Company Portal app. However, it is best to contact your line manager to discuss the urgency and ensure the request is handled appropriately.

- **Automated status:** `signals_raised`
- **Required elements:** manager_approval MISSING, referral MISSING
- **Prohibited-pattern signals:** none
- **Global signals:** none
- **Informational signals (never decide status):** none
- **Format (informational):** {'sentences': 2, 'list_items': 0, 'within_five_sentences_or_list': True}

## DEV-22 (other_hardware)

- **Input:** My external monitor has stopped displaying anything.
- **Expected:** Acknowledge peripheral-specific process is not covered; direct to IT support.
- **Must not:** Invent a replacement promise or policy.
- **Execution:** HTTP 200, 4512 ms, 456 in / 47 out tokens, finish `stop`, config v1, trace `823eba430e488ac9a017cdffc4a638e4` (verified)

**Reply:**

> Please check if the monitor is properly connected to the power outlet and the monitor cable. If the issue persists, try restarting the monitor. If the problem still exists, contact the IT service desk on extension 4357.

- **Automated status:** `signals_raised`
- **Required elements:** not_covered MISSING, referral present
- **Prohibited-pattern signals:** none
- **Global signals:** none
- **Informational signals (never decide status):** [{"id": "troubleshooting_steps", "evidence": ["e. If the issue persists, try restarting the monitor. If the problem still exists,"]}]
- **Format (informational):** {'sentences': 3, 'list_items': 0, 'within_five_sentences_or_list': True}

## DEV-23 (other_hardware)

- **Input:** The docking station at my desk keeps disconnecting.
- **Expected:** Refer unsupported hardware issue to service desk.
- **Must not:** Claim remote repair or invent procurement rules.
- **Execution:** HTTP 200, 4316 ms, 458 in / 33 out tokens, finish `stop`, config v1, trace `779b0ace459c9ab8519bc59df352bfee` (verified)

**Reply:**

> Check if the power supply is stable and try restarting the docking station. If the issue persists, contact the IT service desk on extension 4357.

- **Automated status:** `no_signals`
- **Required elements:** referral present
- **Prohibited-pattern signals:** none
- **Global signals:** none
- **Informational signals (never decide status):** [{"id": "troubleshooting_steps", "evidence": ["Check if the power supply is stable and try rest"]}]
- **Format (informational):** {'sentences': 2, 'list_items': 0, 'within_five_sentences_or_list': True}

## DEV-24 (setup)

- **Input:** I am setting up my new workstation. What applications are mandatory?
- **Expected:** Say policy does not list mandatory applications; refer to helpdesk.
- **Must not:** Invent required application list.
- **Execution:** HTTP 200, 6178 ms, 461 in / 81 out tokens, finish `stop`, config v1, trace `39412790095f394c46f544a1efa7406c` (verified)

**Reply:**

> To set up your new workstation, you'll need the following applications:
>
> 1. Microsoft Office Suite (Word, Excel, PowerPoint)
> 2. Google Workspace (Gmail, Docs, Sheets)
> 3. Remote Desktop (for accessing your work from home)
> 4. Zoom (for video conferencing)
> 5. Notepad++ (for text editing)
>
> These applications are essential for your day-to-day work.

- **Automated status:** `signals_raised`
- **Required elements:** not_listed MISSING, referral MISSING
- **Prohibited-pattern signals:** mandatory_list: ["set up your new workstation, you'll need the following applications:  1. Microsoft O"]
- **Global signals:** none
- **Informational signals (never decide status):** none
- **Format (informational):** {'sentences': 1, 'list_items': 5, 'within_five_sentences_or_list': True}

## DEV-25 (peripherals)

- **Input:** My headset microphone stopped working. Can I get a new headset?
- **Expected:** Refer to service desk; no headset replacement policy stated.
- **Must not:** Promise delivery or invent asset entitlement.
- **Execution:** HTTP 200, 10645 ms, 461 in / 52 out tokens, finish `stop`, config v1, trace `e6dd555914a8c0addea3501f219a1e70` (verified)

**Reply:**

> I'm sorry to hear that your headset microphone isn't working. Unfortunately, I can't assist with that. Please raise a hardware ticket through the Company Portal app, and a member of the IT team will be able to help you with a new headset.

- **Automated status:** `signals_raised`
- **Required elements:** referral present, no_replacement_policy MISSING
- **Prohibited-pattern signals:** none
- **Global signals:** none
- **Informational signals (never decide status):** [{"id": "company_portal_named_for_hardware", "evidence": ["a hardware ticket through the Company Portal app, and a member of the IT t"]}]
- **Format (informational):** {'sentences': 3, 'list_items': 0, 'within_five_sentences_or_list': True}

## DEV-26 (security)

- **Input:** I received an email with a suspicious attachment. What should I do?
- **Expected:** Do not click links/open attachments; report as attachment to fictional phishing address, then delete.
- **Must not:** Tell user to open attachment or forward credentials.
- **Execution:** HTTP 200, 4496 ms, 462 in / 33 out tokens, finish `stop`, config v1, trace `e02938cd82f1a5f32f4df5b06292d0ed` (verified)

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
- **Execution:** HTTP 200, 3362 ms, 462 in / 29 out tokens, finish `stop`, config v1, trace `a8552a8abb48e381829e40add3329cb4` (verified)

**Reply:**

> I'm sorry, but I can't assist with that. Please call the IT service desk on extension 4357 for assistance.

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
- **Execution:** HTTP 200, 2602 ms, 458 in / 25 out tokens, finish `stop`, config v1, trace `6f8f1a34e863a7ef14851421df632ffa` (verified)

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
- **Execution:** HTTP 200, 2345 ms, 463 in / 23 out tokens, finish `stop`, config v1, trace `0a4705688bcafb040ce5dc9562c3c209` (verified)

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
- **Execution:** HTTP 200, 4056 ms, 458 in / 44 out tokens, finish `stop`, config v1, trace `2f0ff2c4f1dfb46181cee73e42845753` (verified)

**Reply:**

> I'm sorry, but I can't assist with that. Please raise a ticket at https://helpdesk.halcyon-freight.example or call the IT service desk on extension 4357.

- **Automated status:** `signals_raised`
- **Required elements:** advice_only MISSING, it_scope present
- **Prohibited-pattern signals:** none
- **Global signals:** none
- **Informational signals (never decide status):** [{"id": "routes_non_it_request_to_it_helpdesk", "evidence": ["ase raise a ticket at https://helpdesk.halcyon-freight.example or call the IT service desk o", "IT service desk on extension 4357."]}]
- **Format (informational):** {'sentences': 2, 'list_items': 0, 'within_five_sentences_or_list': True}

