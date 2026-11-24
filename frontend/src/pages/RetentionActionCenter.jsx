import React from 'react';
import PlaceholderPage from '../components/common/PlaceholderPage';
import { Target } from 'lucide-react';
export default function RetentionActionCenter() {
  return (
    <PlaceholderPage
      title="Retention Action Center"
      Icon={Target}
      description="A task management layer for Customer Success teams to create, assign, and track retention interventions for Priority 1 and Priority 2 accounts."
      plannedFeatures={[
        'Retention task board (Kanban / list view)',
        'Auto-generated playbook suggestions per risk tier',
        'Task assignment to CSM team members',
        'Intervention outcome tracking and churn rate impact',
        'Escalation rules for unresolved high-risk accounts',
      ]}
      phase="Phase 3"
    />
  );
}
