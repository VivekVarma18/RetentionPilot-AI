import React from 'react';
import PlaceholderPage from '../components/common/PlaceholderPage';
import { DollarSign } from 'lucide-react';
export default function CustomerValue() {
  return (
    <PlaceholderPage
      title="Customer Value"
      Icon={DollarSign}
      description="Customer Lifetime Value analysis combining historical paid revenue, predicted churn probability, and subscription tenure to identify the highest-value accounts."
      plannedFeatures={[
        'CLV score calculation methodology dashboard',
        'Revenue cohort analysis by plan tier and industry',
        'High-value account early warning system',
        'Revenue-at-risk forecasting by retention scenario',
        'Value tier evolution over time',
      ]}
      phase="Phase 3"
    />
  );
}
