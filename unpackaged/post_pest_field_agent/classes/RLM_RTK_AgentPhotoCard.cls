/**
 * Field assistant action Add photos. Returns the visit's findings as a Card, which the agent draws
 * with the rlmRtkAgentPhotoCard LWC (Lightning type RLM_RTK_Photo_Card) so the technician adds
 * photos to each finding from the chat.
 */
public with sharing class RLM_RTK_AgentPhotoCard {
    public class Request {
        @InvocableVariable(label='Visit' description='The visit: a work order Id or service appointment Id.' required=true)
        public String visit;
        @InvocableVariable(label='Stage' description='Before or After. Leave empty: inspection visits take Before photos, treatment visits After photos.')
        public String stage;
    }

    public class Response {
        @InvocableVariable(label='Photo Card' description='The findings, each with an Add photo button, shown to the technician.')
        public Card card;
        @InvocableVariable(label='Error' description='Why the card could not be shown, in words to relay to the user.')
        public String error;
    }

    public class Card {
        @AuraEnabled public String title;
        @AuraEnabled public String stage;
        @AuraEnabled public List<Item> findings = new List<Item>();
    }

    public class Item {
        @AuraEnabled public String findingId;
        @AuraEnabled public String label;
        @AuraEnabled public Integer photoCount;
    }

    public class PhotoCardException extends Exception {}

    @InvocableMethod(label='Verdant: Add photos' description='Shows the visit\'s findings in the chat with an Add photo button on each, so the technician takes or picks photos for them.' category='Verdant Field Assistant')
    public static List<Response> run(List<Request> requests) {
        List<Response> responses = new List<Response>();
        for (Request r : requests) {
            Response response = new Response();
            try {
                response.card = build(r);
            } catch (Exception e) {
                response.error = e.getMessage();
            }
            responses.add(response);
        }
        return responses;
    }

    private static Card build(Request r) {
        Id recordId = Id.valueOf(r.visit.trim());
        RLM_RTK_FieldVisit.VisitContext context = RLM_RTK_FieldVisit.getContext(recordId);
        RLM_RTK_Inspection.InspectionState state = RLM_RTK_Inspection.getWorkOrderFindings(context.workOrderId);
        if (state == null || state.findings.isEmpty()) {
            throw new PhotoCardException('This visit has no findings yet. Record the findings first, then add photos.');
        }
        Card card = new Card();
        card.stage = String.isNotBlank(r.stage)
            ? ('After'.equalsIgnoreCase(r.stage.trim()) ? 'After' : 'Before')
            : (context.canInspect == true ? 'Before' : 'After');
        card.title = (card.stage == 'After' ? 'After photos' : 'Photos') + ' for ' + context.accountName;
        for (RLM_RTK_Inspection.FindingView f : state.findings) {
            Item item = new Item();
            item.findingId = f.id;
            List<String> parts = new List<String>();
            for (String part : new List<String>{ f.zone, f.pest, f.evidence }) {
                if (String.isNotBlank(part)) {
                    parts.add(part);
                }
            }
            item.label = String.join(parts, ' · ');
            item.photoCount = (card.stage == 'After' ? f.afterPhotos : f.photos).size();
            card.findings.add(item);
        }
        return card;
    }
}
