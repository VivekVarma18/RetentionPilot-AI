import React from 'react';
import PlaceholderPage from '../components/common/PlaceholderPage';
import { FileBarChart2 } from 'lucide-react';
export default function Reports() {
  return (
    <PlaceholderPage
      title="Reports"
      Icon={FileBarChart2}
      description="Automated report generation for stakeholder distribution, covering churn trends, retention performance, model accuracy, and revenue impact summaries."
      plannedFeatures={[
        'Monthly and quarterly retention summary reports',
        'Executive PDF export with key KPIs and charts',
        'Scheduled report delivery via email',
        'Custom report builder with configurable metrics',
        'Audit trail and compliance documentation',
      ]}
      phase="Phase 3"
    />
  );
}
