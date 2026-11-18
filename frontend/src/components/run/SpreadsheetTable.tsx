import { Box, Typography } from '@mui/material';
import { colors, typeScale } from '../../theme/designTokens';

export function SpreadsheetTable({
  headers,
  rows,
  truncated,
  totalRows,
  maxHeight = 360,
}: {
  headers: string[];
  rows: string[][];
  truncated?: boolean;
  totalRows?: number;
  maxHeight?: number;
}) {
  if (headers.length === 0) {
    return <Typography sx={{ fontSize: typeScale.body, color: 'text.secondary' }}>La hoja no tiene filas.</Typography>;
  }
  return (
    <Box>
      <Box sx={{ overflow: 'auto', maxHeight, border: `1px solid ${colors.border.subtle}`, borderRadius: 1 }}>
        <Box component="table" sx={{ borderCollapse: 'collapse', width: '100%', fontSize: typeScale.caption }}>
          <Box component="thead">
            <Box component="tr">
              {headers.map((h, i) => (
                <Box
                  component="th"
                  key={`${h}-${i}`}
                  sx={{
                    textAlign: 'left',
                    px: 1.25,
                    py: 0.75,
                    fontWeight: 700,
                    bgcolor: colors.background.secondary,
                    borderBottom: `1px solid ${colors.border.subtle}`,
                    whiteSpace: 'nowrap',
                  }}
                >
                  {h}
                </Box>
              ))}
            </Box>
          </Box>
          <Box component="tbody">
            {rows.map((row, i) => (
              <Box component="tr" key={i}>
                {headers.map((_, c) => (
                  <Box
                    component="td"
                    key={c}
                    sx={{ px: 1.25, py: 0.65, borderTop: `1px solid ${colors.border.subtle}`, whiteSpace: 'nowrap' }}
                  >
                    {row[c] ?? ''}
                  </Box>
                ))}
              </Box>
            ))}
          </Box>
        </Box>
      </Box>
      {truncated && totalRows != null && (
        <Typography sx={{ fontSize: typeScale.micro, color: 'text.secondary', mt: 0.75 }}>
          Mostrando {rows.length} de {totalRows} filas. Descarga el fichero para verlo entero.
        </Typography>
      )}
    </Box>
  );
}
