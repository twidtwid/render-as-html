function stateJSON(state) {
  return JSON.stringify(state)
    .replaceAll('BEGIN ARTIFACT STATE DATA', '\\u0042EGIN ARTIFACT STATE DATA')
    .replaceAll('END ARTIFACT STATE DATA', '\\u0045ND ARTIFACT STATE DATA');
}
