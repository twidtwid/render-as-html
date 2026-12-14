// Convert missing APIs and synchronous exceptions to the same rejection path.
const writeClipboard = async text => {
  if (!navigator.clipboard?.writeText) throw new Error('clipboard unavailable');
  await navigator.clipboard.writeText(text);
};
