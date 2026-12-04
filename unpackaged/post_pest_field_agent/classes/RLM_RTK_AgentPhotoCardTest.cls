@IsTest
private class RLM_RTK_AgentPhotoCardTest {
    private static WorkOrder inspectionVisit(Boolean withFindings) {
        Account account = new Account(Name = 'Photo Card Home', ShippingPostalCode = '60108');
        insert account;
        RLM_RTK_Inspection__c inspection = new RLM_RTK_Inspection__c(Account__c = account.Id, Status__c = 'In Progress');
        insert inspection;
        if (withFindings) {
            RLM_RTK_Finding__c kitchen = new RLM_RTK_Finding__c(Inspection__c = inspection.Id, Zone__c = 'Kitchen',
                Pest__c = 'Ants', Evidence__c = 'Live Activity', Severity__c = 'Moderate');
            insert new List<RLM_RTK_Finding__c>{ kitchen, new RLM_RTK_Finding__c(Inspection__c = inspection.Id, Zone__c = 'Garage') };
            insert new ContentVersion(Title = 'counter', PathOnClient = 'counter.jpg', VersionData = Blob.valueOf('jpeg'),
                FirstPublishLocationId = kitchen.Id, RLM_RTK_Photo_Stage__c = 'Before');
        }
        WorkOrder wo = new WorkOrder(AccountId = account.Id, Subject = 'Inspection', RLM_RTK_Inspection__c = inspection.Id);
        insert wo;
        return wo;
    }

    private static RLM_RTK_AgentPhotoCard.Response run(Id visit, String stage) {
        RLM_RTK_AgentPhotoCard.Request request = new RLM_RTK_AgentPhotoCard.Request();
        request.visit = visit;
        request.stage = stage;
        return RLM_RTK_AgentPhotoCard.run(new List<RLM_RTK_AgentPhotoCard.Request>{ request })[0];
    }

    @IsTest
    static void listsEachFindingWithItsPhotoCount() {
        RLM_RTK_AgentPhotoCard.Response response = run(inspectionVisit(true).Id, null);

        Assert.isNull(response.error);
        Assert.areEqual('Before', response.card.stage, 'An inspection visit takes Before photos');
        Assert.areEqual('Photos for Photo Card Home', response.card.title);
        Map<String, Integer> counts = new Map<String, Integer>();
        for (RLM_RTK_AgentPhotoCard.Item item : response.card.findings) {
            counts.put(item.label, item.photoCount);
        }
        Assert.areEqual(new Map<String, Integer>{ 'Kitchen · Ants · Live Activity' => 1, 'Garage' => 0 }, counts);
    }

    @IsTest
    static void afterStageCountsAfterPhotos() {
        RLM_RTK_AgentPhotoCard.Response response = run(inspectionVisit(true).Id, 'after');

        Assert.areEqual('After', response.card.stage);
        for (RLM_RTK_AgentPhotoCard.Item item : response.card.findings) {
            Assert.areEqual(0, item.photoCount);
        }
    }

    @IsTest
    static void asksForFindingsFirst() {
        RLM_RTK_AgentPhotoCard.Response response = run(inspectionVisit(false).Id, null);

        Assert.isNull(response.card);
        Assert.areEqual('This visit has no findings yet. Record the findings first, then add photos.', response.error);
    }
}
