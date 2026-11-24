import React from 'react';
import PlaceholderPage from '../components/common/PlaceholderPage';
import { Upload } from 'lucide-react';
export default function DataImport() {
  return (
    <PlaceholderPage
      title="Data Import"
      Icon={Upload}
      description="Upload new customer subscription snapshots in CSV format for batch churn probability scoring against the active Gradient Boosting model."
      plannedFeatures={[
        'Drag-and-drop CSV upload with schema validation',
        'Automatic column mapping to model feature space',
        'Batch churn probability scoring (gradient_boosting_initial.pkl)',
        'Import history and audit log',
        'Data quality report with anomaly flagging',
      ]}
      phase="Phase 2"
    />
  );
}
