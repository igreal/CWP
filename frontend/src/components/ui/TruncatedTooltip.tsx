/**
 * Tooltip que solo aparece cuando el contenido está truncado (ellipsis).
 */

import React, { useCallback, useLayoutEffect, useRef, useState } from 'react';
import { Box, Tooltip, type TooltipProps } from '@mui/material';

export function getTruncatedTooltipTitle(node: React.ReactNode): string | undefined {
  if (typeof node === 'string' || typeof node === 'number') {
    return String(node);
  }
  return undefined;
}

export interface TruncatedTooltipProps {
  children: React.ReactNode;
  /** Texto del tooltip; si se omite, se infiere cuando `children` es texto plano. */
  title?: React.ReactNode;
  tooltipProps?: Omit<TooltipProps, 'title' | 'children'>;
}

export const TruncatedTooltip: React.FC<TruncatedTooltipProps> = ({
  children,
  title,
  tooltipProps,
}) => {
  const ref = useRef<HTMLElement>(null);
  const [truncated, setTruncated] = useState(false);

  const checkOverflow = useCallback(() => {
    const el = ref.current;
    if (!el) return;
    setTruncated(el.scrollWidth > el.clientWidth + 1);
  }, []);

  useLayoutEffect(() => {
    checkOverflow();
  }, [children, title, checkOverflow]);

  useLayoutEffect(() => {
    const el = ref.current;
    if (!el || typeof ResizeObserver === 'undefined') return undefined;

    const observer = new ResizeObserver(checkOverflow);
    observer.observe(el);
    return () => observer.disconnect();
  }, [checkOverflow]);

  const resolvedTitle = title ?? getTruncatedTooltipTitle(children);
  const showTooltip = truncated && resolvedTitle != null && resolvedTitle !== '';

  return (
    <Tooltip
      title={showTooltip ? resolvedTitle : ''}
      disableHoverListener={!showTooltip}
      enterDelay={400}
      {...tooltipProps}
    >
      <Box
        component="span"
        ref={ref}
        data-truncated-tooltip=""
        sx={{
          display: 'block',
          overflow: 'hidden',
          textOverflow: 'ellipsis',
          whiteSpace: 'nowrap',
          maxWidth: '100%',
          minWidth: 0,
        }}
      >
        {children}
      </Box>
    </Tooltip>
  );
};
