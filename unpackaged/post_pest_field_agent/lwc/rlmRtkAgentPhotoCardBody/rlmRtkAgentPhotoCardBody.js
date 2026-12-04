import { LightningElement, api } from 'lwc';

/** The Add photos card: each finding with an Add photo button. Drawn inside rlmRtkAgentPhotoCard. */
export default class RlmRtkAgentPhotoCardBody extends LightningElement {
    @api value;

    added = {};

    get card() {
        return (this.value && this.value.card) || this.value || {};
    }

    get title() {
        return this.card.title || 'Photos';
    }

    get stage() {
        return this.card.stage === 'After' ? 'After' : 'Before';
    }

    get findings() {
        return (this.card.findings || []).map((f) => {
            const count = (f.photoCount || 0) + (this.added[f.findingId] || 0);
            return {
                ...f,
                count,
                hasPhotos: count > 0,
                countLabel: count === 1 ? '1 photo' : `${count} photos`
            };
        });
    }

    get progress() {
        const all = this.findings;
        return `${all.filter((f) => f.hasPhotos).length} of ${all.length} have photos`;
    }

    handleUploaded(event) {
        const id = event.currentTarget.dataset.id;
        const count = ((event.detail && event.detail.documentIds) || []).length;
        this.added = { ...this.added, [id]: (this.added[id] || 0) + count };
    }
}
