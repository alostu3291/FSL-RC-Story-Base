@IsTest
private class RLM_RTK_McpCheckPhotosTest {
    private class StubGenerator implements RLM_RTK_AI.Generator {
        String reply;
        Integer calls = 0;

        public String generate(String templateName, Map<String, Object> inputs) {
            calls++;
            if (reply == null) {
                throw new CalloutException('Einstein is off');
            }
            return reply;
        }
    }

    private static StubGenerator stub(String reply) {
        StubGenerator generator = new StubGenerator();
        generator.reply = reply;
        RLM_RTK_AI.generator = generator;
        return generator;
    }

    private static WorkOrder visitWithFindings(Map<String, String> zonePests) {
        Account account = new Account(Name = 'Photo Check Home', ShippingPostalCode = '60108');
        insert account;
        RLM_RTK_Inspection__c inspection = new RLM_RTK_Inspection__c(Account__c = account.Id, Status__c = 'In Progress');
        insert inspection;
        List<RLM_RTK_Finding__c> findings = new List<RLM_RTK_Finding__c>();
        for (String zone : zonePests.keySet()) {
            findings.add(new RLM_RTK_Finding__c(Inspection__c = inspection.Id, Zone__c = zone, Pest__c = zonePests.get(zone),
                Evidence__c = 'Live Activity', Severity__c = 'Moderate'));
        }
        insert findings;
        WorkOrder wo = new WorkOrder(AccountId = account.Id, Subject = 'Inspection', RLM_RTK_Inspection__c = inspection.Id);
        insert wo;
        return wo;
    }

    private static void addPhoto(String zone, String stage) {
        RLM_RTK_Finding__c f = [SELECT Id FROM RLM_RTK_Finding__c WHERE Zone__c = :zone LIMIT 1];
        insert new ContentVersion(Title = zone + ' photo', PathOnClient = 'photo.jpg', VersionData = Blob.valueOf('jpeg'),
            FirstPublishLocationId = f.Id, RLM_RTK_Photo_Stage__c = stage);
    }

    private static Map<String, Object> run(Id visit, String zone, String stage) {
        RLM_RTK_McpCheckPhotos.Request request = new RLM_RTK_McpCheckPhotos.Request();
        request.visit = visit;
        request.zone = zone;
        request.stage = stage;
        RLM_RTK_McpTool.Response response = RLM_RTK_McpCheckPhotos.run(new List<RLM_RTK_McpCheckPhotos.Request>{ request })[0];
        Assert.isTrue(response.success, response.error);
        return (Map<String, Object>) JSON.deserializeUntyped(response.result);
    }

    private static Map<String, Object> onlyCheck(Map<String, Object> result) {
        List<Object> checks = (List<Object>) result.get('checks');
        Assert.areEqual(1, checks.size());
        return (Map<String, Object>) checks[0];
    }

    @IsTest
    static void agreesWhenEinsteinSeesWhatWasRecorded() {
        stub('{"pest":"Ants","evidence":"Live Activity","severity":"Moderate","observation":"Ant trail on the counter"}');
        WorkOrder wo = visitWithFindings(new Map<String, String>{ 'Kitchen' => 'Ants', 'Garage' => 'Rodents' });
        addPhoto('Kitchen', 'Before');

        Map<String, Object> result = run(wo.Id, null, null);
        Map<String, Object> check = onlyCheck(result);

        Assert.areEqual('Agrees', check.get('verdict'));
        Assert.areEqual('Ant trail on the counter', ((Map<String, Object>) check.get('einsteinSees')).get('observation'));
        Assert.areEqual(new List<Object>{ 'Garage (Rodents)' }, result.get('findingsWithoutPhotos'));
    }

    @IsTest
    static void listsWhatDiffers() {
        stub('{"pest":"Spiders","evidence":"Live Activity","severity":"Heavy"}');
        WorkOrder wo = visitWithFindings(new Map<String, String>{ 'Kitchen' => 'Ants' });
        addPhoto('Kitchen', 'Before');

        Map<String, Object> check = onlyCheck(run(wo.Id, 'kitchen', 'Before'));

        Assert.areEqual('Differs', check.get('verdict'));
        Assert.areEqual(new List<Object>{
            'pest: recorded Ants, Einstein sees Spiders',
            'severity: recorded Moderate, Einstein sees Heavy'
        }, check.get('differences'));
    }

    @IsTest
    static void afterPhotosCanShowNoPest() {
        StubGenerator generator = stub('{"pest":null,"evidence":null,"severity":"Light","observation":"Clean baseboard"}');
        WorkOrder wo = visitWithFindings(new Map<String, String>{ 'Kitchen' => 'Ants', 'Garage' => 'Rodents' });
        addPhoto('Kitchen', 'Before');
        addPhoto('Kitchen', 'After');

        Map<String, Object> result = run(wo.Id, null, 'After');

        Assert.areEqual('After', result.get('stage'));
        Assert.areEqual('NoPestSeen', onlyCheck(result).get('verdict'));
        Assert.areEqual(1, generator.calls, 'Only the After photo is checked');
    }

    @IsTest
    static void unavailableWithoutEinstein() {
        stub(null);
        WorkOrder wo = visitWithFindings(new Map<String, String>{ 'Kitchen' => 'Ants' });
        addPhoto('Kitchen', 'Before');

        Assert.areEqual('Unavailable', onlyCheck(run(wo.Id, null, null)).get('verdict'));
    }

    @IsTest
    static void checksAtMostMaxPhotos() {
        StubGenerator generator = stub('{"pest":"Ants","evidence":"Live Activity","severity":"Moderate"}');
        List<String> zones = new List<String>{ 'Kitchen', 'Garage', 'Attic', 'Yard', 'Bathrooms' };
        Map<String, String> zonePests = new Map<String, String>();
        for (String zone : zones) {
            zonePests.put(zone, 'Ants');
        }
        WorkOrder wo = visitWithFindings(zonePests);
        for (String zone : zones) {
            addPhoto(zone, 'Before');
        }

        Map<String, Object> result = run(wo.Id, null, null);

        Assert.areEqual(RLM_RTK_McpCheckPhotos.MAX_PHOTOS, ((List<Object>) result.get('checks')).size());
        Assert.areEqual(zones.size() - RLM_RTK_McpCheckPhotos.MAX_PHOTOS, result.get('notChecked'));
        Assert.areEqual(RLM_RTK_McpCheckPhotos.MAX_PHOTOS, generator.calls);
    }

    @IsTest
    static void refusesAVisitWithoutAnInspection() {
        Account account = new Account(Name = 'No Inspection Home');
        insert account;
        WorkOrder wo = new WorkOrder(AccountId = account.Id, Subject = 'Treatment');
        insert wo;
        RLM_RTK_McpCheckPhotos.Request request = new RLM_RTK_McpCheckPhotos.Request();
        request.visit = wo.Id;

        RLM_RTK_McpTool.Response response = RLM_RTK_McpCheckPhotos.run(new List<RLM_RTK_McpCheckPhotos.Request>{ request })[0];

        Assert.isFalse(response.success);
        Assert.areEqual('This visit has no inspection yet. Start the visit first.', response.error);
    }
}
