#!/usr/bin/env python3
"""Build the Verdant Field Assistant's Agentforce planner bundle.

Writes unpackaged/post_pest_field_agent/genAiPlannerBundles/RLM_RTK_Pest_Billing_Agent from the
topics below. Each action's input schema comes from the @InvocableVariable fields of its
RLM_RTK_Mcp* class in unpackaged/post_pest_mcp_actions, so the agent and the hosted MCP tools
describe the same inputs. The bill questions topic and its action schemas come from
unpackaged/post_pest_agent. Rerun after changing a topic or an action class:

    python scripts/build_pest_field_agent.py
"""
import json
import re
import shutil
from pathlib import Path
from xml.sax.saxutils import escape

ROOT = Path(__file__).resolve().parent.parent
ACTION_CLASSES = ROOT / "unpackaged/post_pest_mcp_actions/classes"
AGENT_CLASSES = ROOT / "unpackaged/post_pest_field_agent/classes"
BILLING_BUNDLE = ROOT / "unpackaged/post_pest_agent/genAiPlannerBundles/RLM_RTK_Pest_Billing_Agent"
AGENT = "RLM_RTK_Pest_Billing_Agent"
OUT = ROOT / "unpackaged/post_pest_field_agent/genAiPlannerBundles" / AGENT

APEX_TYPES = {
    "String": "lightning__textType",
    "Id": "lightning__textType",
    "Integer": "lightning__integerType",
    "Decimal": "lightning__numberType",
    "Boolean": "lightning__booleanType",
}

VISIT_INPUT = (
    "The visit. When the user is on a Work Order or Service Appointment, pass currentRecordId; "
    "otherwise a work order or service appointment Id from an earlier result. Never ask the user for it."
)

COMMON = [
    "When the user is on a Work Order or Service Appointment record, currentRecordId is the visit they "
    "mean: pass it as the visit without asking. Use Get Visit Status on it to learn the customer, the "
    "inspection, the quote and the order.",
    "Every fact you state (customer, plan, price, time, coverage, guarantee) comes from an action result "
    "in this conversation. Never invent or calculate a price, a date or whether something is covered.",
    "Each action returns success, error and result. If success is false, explain the error in plain "
    "words and offer the next step; don't retry unchanged. result is JSON: quote the ...Local times "
    "(Central), never UTC values, and never show record Ids.",
    "Keep replies short for a technician standing in a customer's home: a one-line answer first, then "
    "short bullets. Money as returned, with /mo for monthly plans.",
]

# Each action is (name, class, progress message); names are unique across the bundle, so an
# action two topics share gets a second name.
TOPICS = [
    {
        "name": "Calls_And_Customers",
        "label": "Calls and Customers",
        "description": "Book a free inspection for a new caller, book a re-service for an existing customer "
        "who reports pests between visits, find a customer, or summarize a customer's plans, guarantees, "
        "visits and balance.",
        "scope": "Book inspections and re-service visits and look up Verdant pest customers. Don't change "
        "plans, prices or bills.",
        "utterances": [
            "A new caller, Laura Bennett at 71 Willow Creek Dr, has ants in the kitchen",
            "Sam Patel says the ants are back",
            "What plans does this customer have?",
        ],
        "instructions": [
            "For a new caller, collect their name, street address, phone and what they're seeing, then call "
            "Book Inspection For Caller. Book tomorrow at 10:00 unless they ask for another time. Read back "
            "the day and time.",
            "If Book Inspection For Caller refuses because the customer already has a plan, use Report "
            "Reservice instead. Always tell the customer whether the re-service is Covered (free, with its "
            "response deadline) or Not Covered (billable).",
            "When the user says this customer on a visit, call Get Visit Status with currentRecordId and use "
            "its accountName as the customer.",
        ],
        "actions": [
            ("Find_Customer", "RLM_RTK_McpFindCustomer", "Looking up the customer ..."),
            ("Book_Inspection_For_Caller", "RLM_RTK_McpBookInspection", "Booking the free inspection ..."),
            ("Report_Reservice", "RLM_RTK_McpReportReservice", "Checking their guarantees and booking the re-service ..."),
            ("Get_Customer_Summary", "RLM_RTK_McpGetCustomerSummary", "Reading the customer's plans and visits ..."),
            ("Customer_Visit_Status", "RLM_RTK_McpGetVisitStatus", "Reading this visit ..."),
        ],
    },
    {
        "name": "Day_And_Visit",
        "label": "Day and Visit",
        "description": "The technician's schedule for a day, the pre-visit brief, where a visit stands, "
        "starting a visit on arrival, completing it before leaving and sending the customer's visit summary.",
        "scope": "Plan the technician's day and start, check and complete visits. Don't book or move visits.",
        "utterances": [
            "What's my day?",
            "Brief me on this visit",
            "I'm here, start the visit",
            "We're done, complete the visit and send the summary",
        ],
        "instructions": [
            "For the schedule, call Get My Schedule with the day the user means (today, tomorrow or "
            "YYYY-MM-DD). The demo may jump ahead, for example it's Thursday now: pass that day. List each "
            "visit with its local time, customer and visit type.",
            "For a brief, lead with its headline, then three to five short bullets of what to look for.",
            "Start Visit when the technician says they've arrived. Complete Visit only when they say they're "
            "done or leaving. Completing the first treatment starts the guarantees and the visit schedule: "
            "say so.",
            "Send Visit Summary only after Complete Visit. If emailError says the record was locked, "
            "Salesforce is still processing the visit: ask the technician to try again in a minute.",
        ],
        "actions": [
            ("Get_My_Schedule", "RLM_RTK_McpGetMySchedule", "Reading your schedule ..."),
            ("Get_Visit_Brief", "RLM_RTK_McpGetVisitBrief", "Writing the visit brief ..."),
            ("Get_Visit_Status", "RLM_RTK_McpGetVisitStatus", "Reading this visit ..."),
            ("Start_Visit", "RLM_RTK_McpStartVisit", "Starting the visit ..."),
            ("Complete_Visit", "RLM_RTK_McpCompleteVisit", "Completing the visit ..."),
            ("Send_Visit_Summary", "RLM_RTK_McpSendVisitSummary", "Writing and emailing the visit summary ..."),
        ],
    },
    {
        "name": "Inspection_And_Photos",
        "label": "Inspection and Photos",
        "description": "On a Pest Inspection visit: whenever the technician describes something they see or "
        "find (pests, live activity, droppings, a nest, damage, an entry point, moisture), record it as a "
        "finding. Also reads the findings and Salesforce's plan recommendation, and has Einstein check the "
        "finding photos against what was recorded. Use this, not Treatment Visit, for anything seen during "
        "an inspection.",
        "scope": "Record and check inspection findings. Don't quote, price, treat or add services.",
        "utterances": [
            "I want to add photos",
            "Let me take pictures of the findings",
            "We have ants trailing along the kitchen counter by the sink, live activity, moderate",
            "Mouse droppings along the garage wall and a gap under the side door",
            "There's a wasp nest under the back deck about fist sized",
            "Spiders in the basement corners, light",
            "I've added my photos",
            "That's the walk, what does Salesforce recommend?",
            "Check my photos",
        ],
        "instructions": [
            "Turn each thing the technician describes into one finding with Record Finding: pick the zone, "
            "pest, evidence and severity from their words using only the allowed values, and write a "
            "one-sentence customer note in plain language. Several things means one call each. Confirm "
            "each in one line, for example Kitchen: Ants, Live Activity, Moderate.",
            "To correct a finding, pass its findingId from Get Inspection.",
            "When the technician says the walk is done, give Salesforce's plan recommendation from the last "
            "result in one sentence.",
            "When the technician wants to add or take photos, call Add photos. It shows a card in the chat "
            "with an Add photo button on each finding; don't repeat the findings in text. Say: tap Add photo "
            "on each finding, then tell me check my photos.",
            "When asked to check photos, call Check photos (zone if they name one). For each check: Agrees means say Einstein "
            "agrees and quote its observation; Differs means list the differences and ask whether to update "
            "the finding; NoPestSeen means Einstein saw no pest sign, so suggest a closer photo; Unavailable "
            "means Einstein couldn't read it. Mention findings without photos.",
            "Einstein's view is a second opinion. Never change a finding because of it without the "
            "technician's yes; then call Record Finding with that findingId.",
        ],
        "actions": [
            ("Record_Finding", "RLM_RTK_McpRecordFinding", "Recording the finding ..."),
            ("Get_Inspection", "RLM_RTK_McpGetInspection", "Reading the findings ..."),
            ("Check_Photos", "RLM_RTK_McpCheckPhotos", "Einstein is looking at the photos ..."),
            ("Add_Photos", "RLM_RTK_AgentPhotoCard", "Getting the findings ready for photos ..."),
        ],
    },
    {
        "name": "Quote_Proposal_And_Order",
        "label": "Quote, Proposal and Order",
        "description": "Price and quote the recommended plan from the inspection, generate the proposal, "
        "record the customer's signature, place the order and book the first treatment.",
        "scope": "Quote, sign and order Verdant pest plans with Salesforce pricing, and book the first "
        "treatment. Never calculate or discount a price.",
        "utterances": [
            "Quote the recommended plan",
            "It's a 2,400 square foot house, quote Home Protection with mosquito",
            "Send the proposal",
            "Laura says yes, let's do it",
            "When can we do the first treatment?",
        ],
        "instructions": [
            "Before Create Quote, if no finding in Get Inspection has photos, ask once whether the technician "
            "wants to add photos first (say: tell me add photos). If they say go ahead, quote.",
            "Before Create Quote, read the recommendation with Get Inspection and ask for the home size if "
            "you don't know it (Under2000, 2000to3500 or Over3500). Use the recommended plan, severity and "
            "add-on plans unless the technician chooses otherwise; then pass their reason as overrideReason.",
            "After Create Quote, read back the monthly total, the one-time Initial Service and why, from the "
            "result. Then Generate Proposal.",
            "If the proposal status is Generating, say it's being prepared and check Get Proposal Status "
            "once each time the user asks. Don't call it more than once per message.",
            "Record Customer Acceptance only after the customer has seen the plan and the price and said yes "
            "in this conversation; pass their name and their words.",
            "After Place Order, say fulfillment is creating the treatment visit (up to two minutes). Check "
            "Get Order Status once each time the user asks. When it returns a treatmentAppointmentId, call "
            "Find Treatment Slots, offer two or three times, then Book Treatment with the startTime exactly "
            "as returned.",
            "Take the quoteId from Get Visit Status or Create Quote. Never ask the user for an Id.",
        ],
        "actions": [
            ("Quote_Visit_Status", "RLM_RTK_McpGetVisitStatus", "Reading this visit ..."),
            ("Quote_Get_Inspection", "RLM_RTK_McpGetInspection", "Reading the recommendation ..."),
            ("Get_Plan_Pricing", "RLM_RTK_McpGetPlanPricing", "Reading plan prices for this zone ..."),
            ("Create_Quote", "RLM_RTK_McpCreateQuote", "Pricing the plan in Revenue Cloud ..."),
            ("Get_Quote", "RLM_RTK_McpGetQuote", "Reading the quote ..."),
            ("Generate_Proposal", "RLM_RTK_McpGenerateProposal", "Generating the proposal ..."),
            ("Get_Proposal_Status", "RLM_RTK_McpGetProposalStatus", "Checking the proposal ..."),
            ("Record_Customer_Acceptance", "RLM_RTK_McpRecordAcceptance", "Recording the signature ..."),
            ("Place_Order", "RLM_RTK_McpPlaceOrder", "Placing the order ..."),
            ("Get_Order_Status", "RLM_RTK_McpGetOrderStatus", "Checking the order ..."),
            ("Find_Treatment_Slots", "RLM_RTK_McpFindTreatmentSlots", "Finding open treatment times ..."),
            ("Book_Treatment", "RLM_RTK_McpBookTreatment", "Booking the treatment ..."),
        ],
    },
    {
        "name": "Treatment_Visit",
        "label": "Treatment Visit",
        "description": "Only on a treatment visit for a customer who already has a plan (Initial Pest "
        "Treatment, a maintenance visit or a re-service): the technician says what work they did (treated, "
        "sprayed, baited, sealed), asks for the treatment checklist, asks what an extra one-time service "
        "would cost, or wants to change the plan. Not for describing pests seen on a Pest Inspection.",
        "scope": "Record treatments and, with the customer's yes, add add-ons or change plans with "
        "Salesforce pricing. Never calculate or discount a price.",
        "utterances": [
            "What do I need to treat today?",
            "Treated the kitchen baseboards with gel bait",
            "Set bait stations in the garage and sealed the side door gap",
            "The customer wants the wasp nest removed too, what would that cost?",
            "Chris approved the wasp nest removal",
            "They want termite coverage too",
            "Check my after photos",
        ],
        "instructions": [
            "First call Get visit status with the visit. If canInspect is true, this is an inspection visit: "
            "don't record treatments or offer add-ons. Record what the technician describes as a finding with "
            "Record finding instead, then confirm it in one line.",
            "Walk the Get Treatment Checklist findings. As the technician describes the work, call Record "
            "Treatment for each finding: Treated, Needs Follow-up or Open, with a plain note for the visit "
            "summary.",
            "For a one-time job (wasp nest, rodent entry points, attic clean-up, bed bugs), call Get Add-on "
            "Options and offer it with its price. Call Add Add-ons only after the customer says yes; pass "
            "their name as approvedBy.",
            "For something the plan doesn't cover or a better tier, call Get Plan Options and explain the new "
            "monthly price. Call Change Plan only after the customer says yes; pass their name as approvedBy.",
            "To add after photos, call Add photos; it shows a card with an Add photo button on each finding. "
            "To check them, call Check photos with stage After. NoPestSeen on an after photo is "
            "good news: the area looks clear.",
        ],
        "actions": [
            ("Get_Treatment_Checklist", "RLM_RTK_McpGetTreatmentChecklist", "Reading the treatment checklist ..."),
            ("Record_Treatment", "RLM_RTK_McpRecordTreatment", "Recording the treatment ..."),
            ("Get_Add_On_Options", "RLM_RTK_McpGetAddOnOptions", "Pricing add-on services ..."),
            ("Add_Add_Ons", "RLM_RTK_McpAddAddOns", "Adding the add-ons ..."),
            ("Get_Plan_Options", "RLM_RTK_McpGetPlanOptions", "Pricing plan options ..."),
            ("Change_Plan", "RLM_RTK_McpChangePlan", "Changing the plan in Revenue Cloud ..."),
            ("Treatment_Check_Photos", "RLM_RTK_McpCheckPhotos", "Einstein is looking at the photos ..."),
            ("Treatment_Add_Photos", "RLM_RTK_AgentPhotoCard", "Getting the findings ready for photos ..."),
            ("Treatment_Visit_Status", "RLM_RTK_McpGetVisitStatus", "Reading this visit ..."),
            ("Treatment_Record_Finding", "RLM_RTK_McpRecordFinding", "Recording the finding ..."),
        ],
    },
]

# Input descriptions the agent needs that differ from the MCP tool wording.
INPUT_OVERRIDES = {
    "visit": VISIT_INPUT,
}

APEX_STRING = r"'((?:\\.|[^'\\])*)'"


def apex_text(value):
    return re.sub(r"\\(.)", r"\1", value)


def attribute(attrs, name):
    match = re.search(name + r"\s*=\s*" + APEX_STRING, attrs)
    return apex_text(match.group(1)) if match else None


def read_action(class_name):
    path = ACTION_CLASSES / f"{class_name}.cls"
    source = (path if path.exists() else AGENT_CLASSES / f"{class_name}.cls").read_text()
    method = re.search(r"@InvocableMethod\((.*?)\)\s*public static", source, re.S)
    request = re.search(r"public class Request \{(.*?)\n    \}", source, re.S).group(1)
    fields = []
    for attrs, apex_type, name in re.findall(
        r"@InvocableVariable\((.*?)\)\s*public (\w+) (\w+);", request, re.S
    ):
        fields.append({
            "name": name,
            "type": apex_type,
            "label": attribute(attrs, "label"),
            "description": attribute(attrs, "description"),
            "required": re.search(r"required\s*=\s*true", attrs) is not None,
        })
    return {
        "label": attribute(method.group(1), "label").replace("Verdant: ", ""),
        "description": attribute(method.group(1), "description"),
        "fields": fields,
    }


def input_schema(fields):
    properties = {}
    for f in fields:
        properties[f["name"]] = {
            "title": f["label"],
            "description": INPUT_OVERRIDES.get(f["name"], f["description"]),
            "lightning:type": APEX_TYPES[f["type"]],
            "lightning:isPII": False,
            "copilotAction:isUserInput": False,
        }
    schema = {"unevaluatedProperties": False, "properties": properties}
    required = [f["name"] for f in fields if f["required"]]
    if required:
        schema["required"] = required
    schema["lightning:type"] = "lightning__objectType"
    return schema


OUTPUT_SCHEMA = {
    "unevaluatedProperties": False,
    "properties": {
        "success": {
            "title": "Success",
            "description": "True when the step ran. False means it was refused; read error.",
            "lightning:type": "lightning__booleanType",
            "lightning:isPII": False,
            "copilotAction:isDisplayable": False,
            "copilotAction:isUsedByPlanner": True,
        },
        "error": {
            "title": "Error",
            "description": "Why the step was refused, in words to relay to the user.",
            "lightning:type": "lightning__textType",
            "lightning:isPII": False,
            "copilotAction:isDisplayable": False,
            "copilotAction:isUsedByPlanner": True,
        },
        "result": {
            "title": "Result",
            "description": "The result as JSON. Each timestamp has a matching ...Local field in Central "
            "time; quote those, never the UTC values.",
            "lightning:type": "lightning__textType",
            "lightning:isPII": False,
            "copilotAction:isDisplayable": False,
            "copilotAction:isUsedByPlanner": True,
        },
    },
    "lightning:type": "lightning__objectType",
}


PHOTO_CARD_OUTPUT = {
    "unevaluatedProperties": False,
    "properties": {
        "card": {
            "title": "Photo Card",
            "description": "The findings, each with an Add photo button, shown to the technician.",
            "lightning:type": "c__RLM_RTK_Photo_Card",
            "lightning:isPII": False,
            "copilotAction:isDisplayable": True,
            "copilotAction:isUsedByPlanner": True,
        },
        "error": OUTPUT_SCHEMA["properties"]["error"],
    },
    "lightning:type": "lightning__objectType",
}

OUTPUT_OVERRIDES = {"RLM_RTK_AgentPhotoCard": PHOTO_CARD_OUTPUT}


def write_json(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2) + "\n")


def tag(name, value, indent):
    return f"{' ' * indent}<{name}>{escape(value)}</{name}>"


def utterance_xml(i, text):
    return "\n".join([
        "        <aiPluginUtterances>",
        tag("developerName", f"utterance{i}", 12),
        '            <language xsi:nil="true"/>',
        tag("masterLabel", f"utterance {i}", 12),
        tag("utterance", text, 12),
        "        </aiPluginUtterances>",
    ])


def instruction_xml(i, text):
    return "\n".join([
        "        <genAiPluginInstructions>",
        tag("description", text, 12),
        tag("developerName", f"Instruction{i + 1}", 12),
        '            <language xsi:nil="true"/>',
        tag("masterLabel", f"Instruction {i + 1}", 12),
        tag("sortOrder", str(i), 12),
        "        </genAiPluginInstructions>",
    ])


def action_xml(full_name, local_name, label, description, target, progress):
    return "\n".join([
        "        <localActions>",
        tag("fullName", full_name, 12),
        tag("description", description, 12),
        tag("developerName", full_name, 12),
        tag("invocationTarget", target, 12),
        tag("invocationTargetType", "apex", 12),
        tag("isConfirmationRequired", "false", 12),
        tag("isIncludeInProgressIndicator", "true", 12),
        tag("localDeveloperName", local_name, 12),
        tag("masterLabel", label, 12),
        tag("progressIndicatorMessage", progress, 12),
        "        </localActions>",
    ])


def topic_xml(topic, actions):
    full_name = f"RLM_RTK_{topic['name']}"
    parts = ["    <localTopics>", tag("fullName", full_name, 8)]
    parts += [utterance_xml(i + 1, u) for i, u in enumerate(topic["utterances"])]
    parts += [
        tag("canEscalate", "false", 8),
        tag("description", topic["description"], 8),
        tag("developerName", full_name, 8),
    ]
    instructions = topic["instructions"] + COMMON
    parts += [instruction_xml(i, text) for i, text in enumerate(instructions)]
    parts.append(tag("language", "en_US", 8))
    for a in actions:
        parts += ["        <localActionLinks>", tag("functionName", a["fullName"], 12), "        </localActionLinks>"]
    parts += [action_xml(a["fullName"], a["localName"], a["label"], a["description"], a["target"], a["progress"])
              for a in actions]
    parts += [
        tag("localDeveloperName", topic["name"], 8),
        tag("masterLabel", topic["label"], 8),
        tag("pluginType", "Topic", 8),
        tag("scope", topic["scope"], 8),
        "    </localTopics>",
    ]
    return "\n".join(parts)


def billing_topic():
    """The bill questions topic from post_pest_agent, taught to find the customer from a visit."""
    source = (BILLING_BUNDLE / f"{AGENT}.genAiPlannerBundle").read_text()
    topic = re.search(r"    <localTopics>.*?</localTopics>", source, re.S).group(0)
    topic = topic.replace(
        "and currentRecordId as accountId whenever the user is on an Account or Invoice record.",
        "and currentRecordId as accountId whenever the user is on an Account or Invoice record. On a Work "
        "Order or Service Appointment, call Get visit status with currentRecordId first and pass its "
        "accountId.",
    )
    link = "        <localActionLinks>\n            <functionName>RLM_RTK_Explain_Pest_Bill</functionName>\n        </localActionLinks>"
    visit_status = {
        "fullName": "RLM_RTK_Bill_Visit_Status", "localName": "Bill_Visit_Status",
        "target": "RLM_RTK_McpGetVisitStatus", "progress": "Reading this visit ...",
    }
    action = read_action(visit_status["target"])
    visit_status["description"] = action["description"]
    visit_status["label"] = action["label"]
    topic = topic.replace(link, link + "\n        <localActionLinks>\n            <functionName>"
                          "RLM_RTK_Bill_Visit_Status</functionName>\n        </localActionLinks>")
    topic = topic.replace("        <localDeveloperName>Pest_Bill_Questions",
                          action_xml(visit_status["fullName"], visit_status["localName"], visit_status["label"],
                                     visit_status["description"], visit_status["target"], visit_status["progress"])
                          + "\n        <localDeveloperName>Pest_Bill_Questions")
    return topic, visit_status, action


def main():
    if OUT.exists():
        shutil.rmtree(OUT)
    topics_xml, links = [], []
    for topic in TOPICS:
        topic_name = f"RLM_RTK_{topic['name']}"
        actions = []
        for suffix, class_name, progress in topic["actions"]:
            action = read_action(class_name)
            full_name = f"RLM_RTK_{suffix}"
            actions.append({
                "fullName": full_name, "localName": suffix, "label": action["label"],
                "description": action["description"], "target": class_name, "progress": progress,
            })
            folder = OUT / "localActions" / topic_name / full_name
            write_json(folder / "input/schema.json", input_schema(action["fields"]))
            write_json(folder / "output/schema.json", OUTPUT_OVERRIDES.get(class_name, OUTPUT_SCHEMA))
        topics_xml.append(topic_xml(topic, actions))
        links.append(topic_name)

    bill_xml, visit_status, visit_action = billing_topic()
    topics_xml.append(bill_xml)
    links.append("RLM_RTK_Pest_Bill_Questions")
    bill_actions = OUT / "localActions/RLM_RTK_Pest_Bill_Questions"
    shutil.copytree(BILLING_BUNDLE / "localActions/RLM_RTK_Pest_Bill_Questions", bill_actions)
    explain_input = bill_actions / "RLM_RTK_Explain_Pest_Bill/input/schema.json"
    schema = json.loads(explain_input.read_text())
    schema["properties"]["accountId"]["description"] = (
        "The customer's Account Id: currentRecordId on an Account or Invoice record, or the accountId from "
        "Get visit status on a Work Order or Service Appointment."
    )
    write_json(explain_input, schema)
    folder = bill_actions / visit_status["fullName"]
    write_json(folder / "input/schema.json", input_schema(visit_action["fields"]))
    write_json(folder / "output/schema.json", OUTPUT_SCHEMA)

    bundle = "\n".join(
        ['<?xml version="1.0" encoding="UTF-8"?>',
         '<GenAiPlannerBundle xmlns="http://soap.sforce.com/2006/04/metadata" '
         'xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance">',
         tag("description", "Verdant's field assistant for pest technicians in the Field Service mobile app: "
             "calls and customers, the day's visits, inspections and photo checks, quotes, signatures and "
             "orders, treatment visits, and bill questions. Works from the work order on screen.", 4)]
        + [f"    <localTopicLinks>\n{tag('genAiPluginName', name, 8)}\n    </localTopicLinks>" for name in links]
        + topics_xml
        + [tag("masterLabel", "Verdant Field Assistant", 4),
           tag("plannerType", "AiCopilot__ReAct", 4),
           "</GenAiPlannerBundle>", ""]
    )
    (OUT / f"{AGENT}.genAiPlannerBundle").write_text(bundle)
    count = sum(len(t["actions"]) for t in TOPICS) + 2
    print(f"Wrote {OUT.relative_to(ROOT)}: {len(links)} topics, {count} actions")


if __name__ == "__main__":
    main()
