import React, { useEffect, useState } from 'react';
import { useParams } from 'react-router-dom';
import { prescriptionsAPI, appointmentsAPI } from '@/lib/api';
import { useAuth } from '@/contexts/AuthContext';

const PatientDetail: React.FC = () => {
  const { id } = useParams();
  const { user } = useAuth();
  const [patient, setPatient] = useState<any | null>({ id });
  const [form, setForm] = useState({ medication: '', dosage: '', frequency: '', duration: '', notes: '' });

  useEffect(() => {
    // In absence of a direct patient endpoint, we show ID and rely on appointments to show more.
    setPatient({ id });
  }, [id]);

  const handleChange = (e: React.ChangeEvent<HTMLInputElement | HTMLTextAreaElement>) => {
    setForm({ ...form, [e.target.name]: e.target.value });
  };

  const handlePrescribe = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      await prescriptionsAPI.create({
        patientId: id,
        medication: form.medication,
        dosage: form.dosage,
        frequency: form.frequency,
        duration: form.duration,
        notes: form.notes,
      });
      alert('Prescription sent');
      setForm({ medication: '', dosage: '', frequency: '', duration: '', notes: '' });
    } catch (err) {
      console.error('Failed to create prescription', err);
      alert('Failed to send prescription');
    }
  };

  return (
    <div className="p-6 max-w-2xl">
      <h1 className="text-2xl font-bold mb-4">Patient</h1>
      <p className="mb-4">Patient ID: {patient?.id}</p>

      {user?.role === 'doctor' && (
        <div>
          <h2 className="text-lg font-semibold mb-2">Create Prescription</h2>
          <form onSubmit={handlePrescribe} className="grid gap-2">
            <label>
              Medication
              <input name="medication" value={form.medication} onChange={handleChange} className="w-full" />
            </label>
            <label>
              Dosage
              <input name="dosage" value={form.dosage} onChange={handleChange} className="w-full" />
            </label>
            <label>
              Frequency
              <input name="frequency" value={form.frequency} onChange={handleChange} className="w-full" />
            </label>
            <label>
              Duration
              <input name="duration" value={form.duration} onChange={handleChange} className="w-full" />
            </label>
            <label>
              Notes
              <textarea name="notes" value={form.notes} onChange={handleChange} className="w-full" />
            </label>
            <div className="flex gap-2">
              <button className="btn btn-primary" type="submit">Send Prescription</button>
            </div>
          </form>
        </div>
      )}
    </div>
  );
};

export default PatientDetail;
