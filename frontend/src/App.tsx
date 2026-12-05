import { useEffect, useState } from 'react';
import { TerminalLayout } from './layouts/TerminalLayout';
import { useLiveTransactions } from './hooks/useLiveTransactions';
import { api } from './services/api';
import { PageKey } from './types/finance';
import { OverviewPage } from './pages/OverviewPage';
import { LiveTransactionsPage } from './pages/LiveTransactionsPage';
import { TransactionAnalyticsPage } from './pages/TransactionAnalyticsPage';
import { RiskMonitoringPage } from './pages/RiskMonitoringPage';
import { CustomerAnalyticsPage } from './pages/CustomerAnalyticsPage';
import { MerchantAnalyticsPage } from './pages/MerchantAnalyticsPage';
import { InvestigationCenterPage } from './pages/InvestigationCenterPage';
import { SystemHealthPage } from './pages/SystemHealthPage';

export function App() {
  const [activePage, setActivePage] = useState<PageKey>('overview');
  const [selectedInvestigationId, setSelectedInvestigationId] = useState<string | null>(null);

  const {
    wsStatus,
    liveTransactions,
    simulatorState,
    setSimulatorState,
    lastBatchTimestamp,
  } = useLiveTransactions(60);

  useEffect(() => {
    api.getSimulationStatus().then(setSimulatorState).catch(() => {});
  }, [setSimulatorState]);

  const handleStartSim = async () => {
    const state = await api.startSimulation();
    setSimulatorState(state);
  };

  const handlePauseSim = async () => {
    const state = await api.pauseSimulation();
    setSimulatorState(state);
  };

  const handleStopSim = async () => {
    const state = await api.stopSimulation();
    setSimulatorState(state);
  };

  const handleIntervalChange = async (interval_ms: number) => {
    const state = await api.configureSimulation({ interval_ms });
    setSimulatorState(state);
  };

  const handleOpenInvestigation = (investigationId: string) => {
    setSelectedInvestigationId(investigationId);
    setActivePage('investigations');
  };

  return (
    <TerminalLayout
      activePage={activePage}
      onSelectPage={setActivePage}
      wsStatus={wsStatus}
      simulatorState={simulatorState}
      onStartSim={handleStartSim}
      onPauseSim={handlePauseSim}
      onStopSim={handleStopSim}
      onChangeInterval={handleIntervalChange}
    >
      {activePage === 'overview' && <OverviewPage liveTransactions={liveTransactions} />}
      {activePage === 'live' && (
        <LiveTransactionsPage
          liveTransactions={liveTransactions}
          lastBatchTimestamp={lastBatchTimestamp}
        />
      )}
      {activePage === 'analytics' && <TransactionAnalyticsPage />}
      {activePage === 'risk' && (
        <RiskMonitoringPage onOpenInvestigation={handleOpenInvestigation} />
      )}
      {activePage === 'customers' && <CustomerAnalyticsPage />}
      {activePage === 'merchants' && <MerchantAnalyticsPage />}
      {activePage === 'investigations' && (
        <InvestigationCenterPage initialInvestigationId={selectedInvestigationId} />
      )}
      {activePage === 'health' && <SystemHealthPage wsStatus={wsStatus} />}
    </TerminalLayout>
  );
}

export default App;
