import { LightningElement, api } from 'lwc';

/**
 * Agentforce renderer for the Add photos action. The desktop agent panel reports "There was a problem
 * rendering" when the card is the renderer itself but draws it as a child, so the card is
 * rlmRtkAgentPhotoCardBody.
 */
export default class RlmRtkAgentPhotoCard extends LightningElement {
    @api value;

    failed = false;

    errorCallback() {
        this.failed = true;
    }
}
