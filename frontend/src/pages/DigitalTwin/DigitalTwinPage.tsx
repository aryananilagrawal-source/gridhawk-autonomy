import React, { useEffect, useRef, useState } from 'react';
import { useQuery } from '@tanstack/react-query';
import * as THREE from 'three';
import { api } from '../../services/api';
import { LoadingState, Panel, StatusBadge } from '../../components/common/UI';

interface TwinAsset {
  id: string;
  asset_code: string;
  name: string;
  category: string;
  lat: number;
  lon: number;
  elevation_m: number;
  health_status: string;
  health_score: number;
  maintenance_priority: string;
  defect_count: number;
  critical_defects: number;
}

export function DigitalTwinPage() {
  const containerRef = useRef<HTMLDivElement | null>(null);
  const [selected, setSelected] = useState<TwinAsset | null>(null);

  const twin = useQuery({
    queryKey: ['digital-twin'],
    queryFn: () => api.get<{ health_rule_note: string; assets: TwinAsset[] }>('/digital-twin/assets'),
  });

  useEffect(() => {
    const el = containerRef.current;
    if (!el || !twin.data?.assets?.length) return;

    const width = el.clientWidth || 720;
    const height = 400;
    const scene = new THREE.Scene();
    scene.background = new THREE.Color('#060A13');

    const camera = new THREE.PerspectiveCamera(48, width / height, 0.1, 1000);
    camera.position.set(18, 16, 26);
    camera.lookAt(0, 2, 0);

    const renderer = new THREE.WebGLRenderer({ antialias: true });
    renderer.setSize(width, height);
    el.innerHTML = '';
    el.appendChild(renderer.domElement);

    const ambient = new THREE.AmbientLight(0xffffff, 0.7);
    const dir = new THREE.DirectionalLight(0x45b8f5, 1.1);
    dir.position.set(15, 30, 15);
    scene.add(ambient, dir);

    const grid = new THREE.GridHelper(60, 30, 0x1e2d44, 0x101a2b);
    scene.add(grid);

    const towers = twin.data.assets.filter((a) => a.category === 'TOWER');
    const towerMeshes: THREE.Mesh[] = [];
    const linePoints: THREE.Vector3[] = [];

    towers.forEach((t, idx) => {
      const z = (idx - towers.length / 2) * 4.5;
      const color =
        t.health_status === 'CRITICAL'
          ? 0xef6464
          : t.health_status === 'MAJOR_DEFECT' || t.health_status === 'MINOR_DEFECT'
          ? 0xf2b84b
          : 0x45d6b0;

      const geo = new THREE.CylinderGeometry(0.35, 0.9, 5.5, 4);
      const mat = new THREE.MeshStandardMaterial({ color, wireframe: false, roughness: 0.4, metalness: 0.6 });
      const mesh = new THREE.Mesh(geo, mat);
      mesh.position.set(0, 2.75, z);
      mesh.userData = { asset: t };
      scene.add(mesh);
      towerMeshes.push(mesh);

      // Cross-arm
      const armGeo = new THREE.BoxGeometry(3.2, 0.2, 0.25);
      const arm = new THREE.Mesh(armGeo, new THREE.MeshStandardMaterial({ color: 0x8d9cb1 }));
      arm.position.set(0, 4.8, z);
      scene.add(arm);

      linePoints.push(new THREE.Vector3(-1.3, 4.8, z));
    });

    if (linePoints.length > 1) {
      const lineGeo = new THREE.BufferGeometry().setFromPoints(linePoints);
      const lineMat = new THREE.LineBasicMaterial({ color: 0x45b8f5 });
      scene.add(new THREE.Line(lineGeo, lineMat));

      const linePointsR = linePoints.map((p) => new THREE.Vector3(1.3, p.y, p.z));
      scene.add(new THREE.Line(new THREE.BufferGeometry().setFromPoints(linePointsR), lineMat));
    }

    let angle = 0;
    let frameId = 0;
    const animate = () => {
      frameId = requestAnimationFrame(animate);
      angle += 0.0025;
      camera.position.x = Math.sin(angle) * 24;
      camera.position.z = Math.cos(angle) * 26;
      camera.lookAt(0, 2.5, 0);
      renderer.render(scene, camera);
    };
    animate();

    return () => {
      cancelAnimationFrame(frameId);
      renderer.dispose();
    };
  }, [twin.data]);

  if (twin.isLoading) return <LoadingState />;
  const active = selected || twin.data?.assets[0];

  return (
    <div className="space-y-4">
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-4">
        <Panel
          title="3D Corridor Digital Twin"
          subtitle={twin.data?.health_rule_note}
          className="lg:col-span-8"
        >
          <div ref={containerRef} className="w-full h-[400px] rounded border border-white/10 overflow-hidden" />
        </Panel>

        <Panel title="Twin Asset Health Inspector" className="lg:col-span-4">
          <div className="space-y-2 max-h-[380px] overflow-y-auto pr-1">
            {(twin.data?.assets || []).map((a) => (
              <button
                key={a.id}
                onClick={() => setSelected(a)}
                className={`w-full text-left p-2.5 rounded border ${
                  active?.id === a.id ? 'bg-aero-elevated border-aero-accent/50' : 'bg-aero-surface border-white/5'
                }`}
              >
                <div className="flex justify-between items-center">
                  <span className="font-mono text-xs text-aero-accent">{a.asset_code}</span>
                  <StatusBadge status={a.health_status} />
                </div>
                <div className="flex justify-between text-[11px] font-mono text-aero-muted mt-1">
                  <span>Score: {a.health_score.toFixed(0)}/100</span>
                  <span>Defects: {a.defect_count}</span>
                </div>
              </button>
            ))}
          </div>
        </Panel>
      </div>
    </div>
  );
}
