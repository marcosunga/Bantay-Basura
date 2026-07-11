"""
Rule-based knowledge base for the IWM chatbot.

Each intent has:
  - tag: internal identifier (also returned to the frontend for analytics)
  - patterns: keywords/phrases that trigger this intent (Filipino + English,
    since residents mix both — "Taglish" — when asking about waste concerns)
  - response: the answer text
  - quick_replies: optional follow-up chips shown under the answer

This keeps the assistant honest and auditable for an LGU: every canned
answer can be reviewed by the ENRO (Environment & Natural Resources Office)
before publishing, unlike a purely generative bot.
"""

INTENTS = [
    {
        "tag": "greeting",
        "patterns": ["hello", "hi", "kumusta", "magandang araw", "hey", "good morning", "good afternoon"],
        "response": "Kumusta! I'm Basura Bot, your assistant for waste management concerns in the LGU. "
                    "You can ask me about segregation rules, collection schedules, how to report illegal "
                    "dumping, composting, or the penalties under RA 9003.",
        "quick_replies": ["Segregation rules", "Collection schedule", "Report illegal dumping"],
    },
    {
        "tag": "segregation_rules",
        "patterns": ["segregat", "sort", "paghihiwalay", "classify", "category", "categories", "types of waste",
                     "biodegradable", "non-biodegradable", "recyclable"],
        "response": "Under RA 9003 (Ecological Solid Waste Management Act), household waste must be "
                    "segregated at source into at least three bins:\n"
                    "• Biodegradable (green) — food scraps, garden waste, wet market waste\n"
                    "• Recyclable (blue) — clean paper, bottles, cans, plastics for recovery\n"
                    "• Residual (black) — diapers, sachets, styrofoam, and other non-recyclables\n"
                    "Special/hazardous waste (batteries, e-waste, used oil, medical waste) needs separate "
                    "drop-off — ask me about 'special waste' for nearby collection points.",
        "quick_replies": ["Special waste", "Composting tips", "Collection schedule"],
    },
    {
        "tag": "special_waste",
        "patterns": ["special waste", "hazardous", "e-waste", "battery", "batteries", "used oil", "medical waste",
                     "expired medicine"],
        "response": "Special/hazardous waste (batteries, electronics, used motor oil, paint, expired medicine, "
                    "medical waste) should NOT go in your regular bins. Bring these to the Materials Recovery "
                    "Facility (MRF) or the scheduled e-waste drop-off, usually held monthly at the barangay "
                    "hall. Check the barangay bulletin or ask your barangay ENRO focal person for the exact date.",
        "quick_replies": ["Composting tips", "Report a concern"],
    },
    {
        "tag": "composting",
        "patterns": ["compost", "abono", "fertilizer", "food waste", "vermicompost", "backyard composting"],
        "response": "Composting biodegradable waste at home cuts what needs collection by up to half:\n"
                    "1. Use a bin or pit for fruit/veg scraps, dry leaves, and eggshells — avoid meat, dairy, "
                    "and oily food to prevent pests.\n"
                    "2. Keep a 3:1 ratio of 'brown' (dry leaves, paper) to 'green' (kitchen scraps) material.\n"
                    "3. Turn every 1–2 weeks; finished compost in 4–8 weeks depending on climate.\n"
                    "Many barangays lend out compost bins for free — ask at your barangay hall.",
        "quick_replies": ["Segregation rules", "Collection schedule"],
    },
    {
        "tag": "collection_schedule",
        "patterns": ["schedule", "kailan", "when is collection", "truck", "pickup", "pick up", "what time",
                     "collection day"],
        "response": "Collection schedules are set per barangay and waste type (biodegradable is usually "
                    "collected more frequently than residual, to reduce odor and pests). Check the Dashboard "
                    "page for your barangay's latest recorded pickups, or ask your barangay hall for the "
                    "posted weekly schedule. If a truck missed your street, file a report through the "
                    "Reports page and it will be flagged to the hauler.",
        "quick_replies": ["Report missed collection", "Segregation rules"],
    },
    {
        "tag": "illegal_dumping",
        "patterns": ["illegal dumping", "tapon", "dumping", "dumpsite", "throwing garbage", "littering",
                     "burning garbage", "sunog basura"],
        "response": "Illegal dumping and open burning of waste are prohibited under RA 9003 and can carry "
                    "fines of ₱300–₱1,000 (or higher for repeat/serious offenses) plus possible community "
                    "service. If you'd like to report an incident with a location, go to the Reports page — "
                    "your report is logged and routed to the barangay ENRO focal person. Photos and the exact "
                    "street/landmark help a lot.",
        "quick_replies": ["File a report", "What is RA 9003?"],
    },
    {
        "tag": "ra9003",
        "patterns": ["ra 9003", "republic act 9003", "ecological solid waste management act", "the law", "legal basis"],
        "response": "Republic Act 9003, the Ecological Solid Waste Management Act of 2000, requires every "
                    "LGU to: (1) set up a Materials Recovery Facility (MRF) per barangay or cluster, "
                    "(2) implement source segregation, (3) close or rehabilitate open dumpsites, and "
                    "(4) divert a rising percentage of waste from disposal each year through recycling and "
                    "composting. LGUs that don't comply can face administrative and criminal liability under "
                    "the law.",
        "quick_replies": ["Diversion rate", "Segregation rules"],
    },
    {
        "tag": "diversion_rate",
        "patterns": ["diversion rate", "target", "how much waste diverted", "recycling rate", "compliance"],
        "response": "Diversion rate is the share of total waste kept out of the landfill/disposal facility "
                    "through recycling, composting, and recovery. You can see this LGU's actual monthly "
                    "diversion rate and its trend against the target on the Dashboard and Predictive "
                    "Analytics pages.",
        "quick_replies": ["Open dashboard", "See forecast"],
    },
    {
        "tag": "forecast_help",
        "patterns": ["forecast", "predict", "prediction", "next month", "future waste", "trend", "projected"],
        "response": "The Predictive Analytics page projects waste volumes for the next 6 months per waste "
                    "type, using historical collection trends plus seasonal patterns (e.g. waste typically "
                    "rises in Nov–Jan due to the holidays). It also flags when residual waste growth could "
                    "strain hauling capacity, so the ENRO office can plan trucks and MRF staffing ahead of time.",
        "quick_replies": ["Open predictive analytics", "Diversion rate"],
    },
    {
        "tag": "report_howto",
        "patterns": ["how to report", "file a complaint", "reklamo", "submit a report", "report a problem",
                     "who do i contact", "contact enro"],
        "response": "To file a report: open the Reports page, choose a category (illegal dumping, missed "
                    "collection, overflowing bin, burning, or other), describe what you saw, and add the "
                    "barangay/location. You may submit anonymously, though leaving contact info helps if the "
                    "ENRO office needs to follow up.",
        "quick_replies": ["File a report now"],
    },
    {
        "tag": "landfill_safety",
        "patterns": ["landfill collapse", "landfill safety", "binaliw", "landslide", "dumpsite collapse",
                     "is the landfill safe", "landfill accident", "waste pile collapse", "garbage landslide"],
        "response": "After the January 2026 Binaliw landfill collapse in Cebu City, which killed 36 people, "
                    "this LGU added a Landfill Safety Monitor that tracks waste height, slope, rainfall "
                    "saturation, and benching compliance at local disposal sites, with automatic advisories "
                    "when a safety threshold is crossed. You can check current status on the Landfill Safety "
                    "page — and if you notice cracks, unusual pile height, or standing water at a disposal "
                    "site, please report it right away.",
        "quick_replies": ["Open Landfill Safety Monitor", "Report a hazard"],
    },
    {
        "tag": "thanks",
        "patterns": ["thank", "salamat", "thanks", "ty"],
        "response": "Walang anuman! Happy to help keep our barangays clean. Let me know if you have another "
                    "waste management question.",
        "quick_replies": [],
    },
]

FALLBACK_RESPONSE = (
    "I don't have a ready answer for that yet — I'm focused on waste segregation, collection schedules, "
    "composting, illegal dumping reports, RA 9003, and diversion targets. Could you rephrase, or would you "
    "like to file a report or browse the Dashboard instead?"
)

FALLBACK_QUICK_REPLIES = ["Segregation rules", "Collection schedule", "File a report"]
