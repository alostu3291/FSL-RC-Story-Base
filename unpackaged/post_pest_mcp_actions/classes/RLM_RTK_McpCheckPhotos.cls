/**
 * Verdant field assistant tool check_photos. Einstein looks at the latest photo on each finding of a
 * visit's inspection and the result says whether it agrees with what the technician recorded.
 * Photos are added on the inspection walk first; this only reads them. One Einstein call per photo,
 * so a call checks at most MAX_PHOTOS findings.
 */
public with sharing class RLM_RTK_McpCheckPhotos {
    @TestVisible
    private static final Integer MAX_PHOTOS = 4;

    public class Request {
        @InvocableVariable(label='Visit' description='The visit: a work order Id or service appointment Id.' required=true)
        public String visit;
        @InvocableVariable(label='Zone' description='Only check findings in this area of the home, for example Kitchen.')
        public String zone;
        @InvocableVariable(label='Stage' description='Before (inspection photos, the default) or After (treatment photos).')
        public String stage;
    }

    public class CheckPhotosException extends Exception {}

    @InvocableMethod(label='Verdant: Check photos' description='Einstein looks at the latest photo on each finding (or the findings in one zone) and says what it sees, and whether that agrees with the pest, evidence and severity the technician recorded.' category='Verdant Field Assistant')
    public static List<RLM_RTK_McpTool.Response> run(List<Request> requests) {
        List<RLM_RTK_McpTool.Response> responses = new List<RLM_RTK_McpTool.Response>();
        for (Request r : requests) {
            RLM_RTK_McpTool.Response response = new RLM_RTK_McpTool.Response();
            try {
                response.result = JSON.serialize(check(r), true);
                response.success = true;
            } catch (Exception e) {
                response.success = false;
                response.error = e.getMessage();
            }
            responses.add(response);
        }
        return responses;
    }

    private static Map<String, Object> check(Request r) {
        Id recordId = Id.valueOf(r.visit.trim());
        Id workOrderId = recordId.getSObjectType() == ServiceAppointment.SObjectType
            ? [SELECT ParentRecordId FROM ServiceAppointment WHERE Id = :recordId].ParentRecordId
            : recordId;
        RLM_RTK_Inspection.InspectionState state = RLM_RTK_Inspection.getWorkOrderFindings(workOrderId);
        if (state == null) {
            throw new CheckPhotosException('This visit has no inspection yet. Start the visit first.');
        }
        Boolean after = 'After'.equalsIgnoreCase(r.stage);
        List<Object> checks = new List<Object>();
        List<String> withoutPhotos = new List<String>();
        Integer notChecked = 0;
        for (RLM_RTK_Inspection.FindingView f : state.findings) {
            if (String.isNotBlank(r.zone) && !r.zone.trim().equalsIgnoreCase(f.zone)) {
                continue;
            }
            List<RLM_RTK_Inspection.PhotoView> photos = after ? f.afterPhotos : f.photos;
            if (photos.isEmpty()) {
                withoutPhotos.add(f.zone + (f.pest == null ? '' : ' (' + f.pest + ')'));
            } else if (checks.size() == MAX_PHOTOS) {
                notChecked++;
            } else {
                RLM_RTK_Inspection.PhotoView photo = photos[photos.size() - 1];
                checks.add(compare(f, photo, RLM_RTK_AI.suggestFromPhoto(f.id, photo.documentId)));
            }
        }
        return new Map<String, Object>{
            'stage' => after ? 'After' : 'Before',
            'checks' => checks,
            'findingsWithoutPhotos' => withoutPhotos,
            'notChecked' => notChecked
        };
    }

    @TestVisible
    private static Map<String, Object> compare(RLM_RTK_Inspection.FindingView f, RLM_RTK_Inspection.PhotoView photo,
            RLM_RTK_AI.FindingSuggestion seen) {
        Map<String, Object> check = new Map<String, Object>{
            'findingId' => f.id,
            'zone' => f.zone,
            'photo' => photo.title,
            'recorded' => new Map<String, Object>{ 'pest' => f.pest, 'evidence' => f.evidence, 'severity' => f.severity }
        };
        if (seen == null) {
            check.put('verdict', 'Unavailable');
            return check;
        }
        check.put('einsteinSees', new Map<String, Object>{
            'pest' => seen.pest, 'evidence' => seen.evidence, 'severity' => seen.severity, 'observation' => seen.observation
        });
        if (seen.pest == null && seen.evidence == null) {
            check.put('verdict', 'NoPestSeen');
            return check;
        }
        List<String> differences = new List<String>();
        addDifference(differences, 'pest', f.pest, seen.pest);
        addDifference(differences, 'evidence', f.evidence, seen.evidence);
        addDifference(differences, 'severity', f.severity, seen.severity);
        check.put('verdict', differences.isEmpty() ? 'Agrees' : 'Differs');
        check.put('differences', differences);
        return check;
    }

    private static void addDifference(List<String> differences, String field, String recorded, String seen) {
        if (seen != null && !seen.equalsIgnoreCase(recorded)) {
            differences.add(field + ': recorded ' + (recorded == null ? 'nothing' : recorded) + ', Einstein sees ' + seen);
        }
    }
}
