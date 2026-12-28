import React from 'react';
import { describe, it, expect } from 'vitest';
import { render, screen } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { LoginPage } from '../pages/LoginPage';
import { MetricCard, StatusBadge } from '../components/common/UI';

describe('AERO-GRID UI Components', () => {
  it('renders LoginPage with operator credentials form', () => {
    render(
      <MemoryRouter>
        <LoginPage />
      </MemoryRouter>
    );
    expect(screen.getByText(/AERO-GRID COMMAND/i)).toBeInTheDocument();
    expect(screen.getByRole('button', { name: /Authenticate/i })).toBeInTheDocument();
  });

  it('renders MetricCard and StatusBadge accurately', () => {
    render(
      <div>
        <MetricCard label="Active UAVs" value={3} sub="Simulated" tone="accent" />
        <StatusBadge status="APPROVED" />
      </div>
    );
    expect(screen.getByText('Active UAVs')).toBeInTheDocument();
    expect(screen.getByText('3')).toBeInTheDocument();
    expect(screen.getByText('APPROVED')).toBeInTheDocument();
  });
});
