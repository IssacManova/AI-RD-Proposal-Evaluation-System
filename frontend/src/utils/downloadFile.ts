import api from '../api/axios';

/**
 * Fetch a protected PDF endpoint with the user's JWT Bearer token and either
 * open it inline in a new browser tab or trigger a local file download.
 */
export async function fetchAuthenticatedPdf(
  endpoint: string,
  filename: string,
  inline: boolean = false,
): Promise<void> {
  const response = await api.get(endpoint, {
    params: { inline },
    responseType: 'blob',
  });

  const blob = new Blob([response.data], { type: 'application/pdf' });
  const blobUrl = URL.createObjectURL(blob);

  if (inline) {
    window.open(blobUrl, '_blank', 'noopener,noreferrer');
    setTimeout(() => URL.revokeObjectURL(blobUrl), 60_000);
    return;
  }

  const link = document.createElement('a');
  link.href = blobUrl;
  link.download = filename.endsWith('.pdf') ? filename : `${filename}.pdf`;
  document.body.appendChild(link);
  link.click();
  link.remove();
  setTimeout(() => URL.revokeObjectURL(blobUrl), 10_000);
}
