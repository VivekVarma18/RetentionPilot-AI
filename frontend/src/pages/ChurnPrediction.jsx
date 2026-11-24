import React from 'react';
import PlaceholderPage from '../components/common/PlaceholderPage';
import { Zap } from 'lucide-react';
export default function ChurnPrediction() {
  return (
    <PlaceholderPage
      title="Churn Prediction"
      Icon={Zap}
      description="Real-time single-account churn probability scoring using the active Gradient Boosting model, with SHAP-based feature explanations for each prediction."
      plannedFeatures={[
        'Single-account prediction form with live probability output',
        'SHAP waterfall chart explaining individual prediction drivers',
        'Side-by-side comparison of multiple accounts',
        'Threshold sensitivity analysis (adjust classification cutoff)',
        'Prediction audit log for compliance tracking',
      ]}
      phase="Phase 2"
    />
  );
}
