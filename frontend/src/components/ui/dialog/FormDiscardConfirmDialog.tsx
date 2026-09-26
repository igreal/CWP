import React from 'react';
import { useTranslation } from '../../../i18n/useTranslation';
import { CorporateConfirmDialog } from './CorporateConfirmDialog';

export type FormDiscardConfirmDialogProps = {
  open: boolean;
  onCancel: () => void;
  onConfirm: () => void;
};

export const FormDiscardConfirmDialog: React.FC<FormDiscardConfirmDialogProps> = ({
  open,
  onCancel,
  onConfirm,
}) => {
  const { t } = useTranslation();

  return (
    <CorporateConfirmDialog
      open={open}
      onClose={onCancel}
      intent="discard"
      title={t('common.confirmDialog.unsavedTitle')}
      hint={t('common.confirmDialog.unsavedHint')}
      confirmLabel={t('common.confirmDialog.discardChanges')}
      onConfirm={onConfirm}
    >
      {t('common.confirmDialog.unsavedMessage')}
    </CorporateConfirmDialog>
  );
};
