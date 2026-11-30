import { render, screen } from '@testing-library/react';
import { afterEach, expect, it, vi } from 'vitest';
import { api } from '../api/client';
import { Upload } from '../features/Upload';
afterEach(() => vi.restoreAllMocks());
for (const state of ['disabled', 'failed'] as const) {
  it(`does not expose upload controls when capability is ${state}`, async () => {
    const capability = vi.spyOn(api, 'inspectionCapability');
    if (state === 'failed') capability.mockRejectedValue(new Error('offline'));
    else capability.mockResolvedValue({available:false, uploads_available:false, reason:null});
    const page = {items:[],page:{limit:100,offset:0,has_more:false}};
    vi.spyOn(api,'datasets').mockResolvedValue(page);
    vi.spyOn(api,'uploads').mockResolvedValue(page);
    const upload = vi.spyOn(api,'upload');
    render(<Upload />);
    expect(await screen.findByText(/Use the local inspection dashboard/)).toBeVisible();
    expect(screen.queryByLabelText('Select PNG or JPEG')).toBeNull();
    expect(screen.queryByLabelText('Requested dataset')).toBeNull();
    expect(screen.queryByRole('button',{name:'Create upload request'})).toBeNull();
    expect(upload).not.toHaveBeenCalled();
  });
}
