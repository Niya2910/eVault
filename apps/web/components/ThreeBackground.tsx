"use client";

import { useEffect, useRef } from "react";

export default function ThreeBackground() {
  const mountRef = useRef<HTMLDivElement | null>(null);

  useEffect(() => {
    const mount = mountRef.current;
    if (!mount) return;
    const host = mount;
    const reduced = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    let dispose: (() => void) | null = null;
    let cancelled = false;

    (async () => {
      try {
        const THREE = await import("three");
        const scene = new THREE.Scene();
        scene.fog = new THREE.FogExp2(0x050a14, 0.05);
        const camera = new THREE.PerspectiveCamera(58, 1, 0.1, 100);
        camera.position.z = 15;

        const renderer = new THREE.WebGLRenderer({
          alpha: true,
          antialias: true,
          powerPreference: "low-power",
        });
        renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 1.5));
        renderer.setClearColor(0x000000, 0);
        host.appendChild(renderer.domElement);

        const count = reduced ? 70 : 170;
        const positions = new Float32Array(count * 3);
        for (let i = 0; i < count; i += 1) {
          positions[i * 3] = (Math.random() - 0.5) * 36;
          positions[i * 3 + 1] = (Math.random() - 0.5) * 22;
          positions[i * 3 + 2] = (Math.random() - 0.5) * 15;
        }
        const fieldGeo = new THREE.BufferGeometry();
        fieldGeo.setAttribute("position", new THREE.BufferAttribute(positions, 3));
        const fieldMat = new THREE.PointsMaterial({
          color: 0x6fb3ff,
          size: 0.055,
          transparent: true,
          opacity: 0.5,
          depthWrite: false,
        });
        const field = new THREE.Points(fieldGeo, fieldMat);
        scene.add(field);

        const core = new THREE.Mesh(
          new THREE.IcosahedronGeometry(2.3, 1),
          new THREE.MeshPhongMaterial({
            color: 0x4f8eff,
            wireframe: true,
            transparent: true,
            opacity: 0.15,
            emissive: 0x0a2a5a,
            emissiveIntensity: 0.7,
          })
        );
        core.position.set(8, -3.5, -7);
        scene.add(core);

        const ring = new THREE.Mesh(
          new THREE.TorusGeometry(1.7, 0.55, 40, 90),
          new THREE.MeshStandardMaterial({
            color: 0xd4af37,
            wireframe: true,
            transparent: true,
            opacity: 0.07,
          })
        );
        ring.position.set(-8.5, 4.5, -8);
        scene.add(ring);

        scene.add(new THREE.AmbientLight(0xffffff, 0.45));
        const key = new THREE.DirectionalLight(0x9fc0ff, 0.9);
        key.position.set(4, 6, 8);
        scene.add(key);

        function resize() {
          const w = host.clientWidth || 1;
          const h = host.clientHeight || 1;
          camera.aspect = w / h;
          camera.updateProjectionMatrix();
          renderer.setSize(w, h);
        }
        resize();
        const onResize = () => resize();
        window.addEventListener("resize", onResize);

        const speed = reduced ? 0.14 : 0.32;
        let frame = 0;
        let last = performance.now();
        const tick = (now: number) => {
          if (cancelled) return;
          if (!document.hidden) {
            const dt = Math.min(0.05, (now - last) / 1000);
            last = now;
            field.rotation.y += dt * speed * 0.55;
            field.rotation.x += dt * speed * 0.12;
            core.rotation.y += dt * speed * 0.5;
            core.rotation.x += dt * speed * 0.18;
            ring.rotation.z += dt * speed * 0.32;
            ring.rotation.y += dt * speed * 0.22;
            renderer.render(scene, camera);
          }
          frame = requestAnimationFrame(tick);
        };
        frame = requestAnimationFrame(tick);

        dispose = () => {
          cancelAnimationFrame(frame);
          window.removeEventListener("resize", onResize);
          fieldGeo.dispose();
          fieldMat.dispose();
          scene.traverse((obj) => {
            if (obj instanceof THREE.Mesh) {
              obj.geometry.dispose();
              const material = obj.material as { dispose?: () => void };
              material.dispose?.();
            }
          });
          renderer.dispose();
          if (renderer.domElement.parentNode === host) {
            host.removeChild(renderer.domElement);
          }
        };
      } catch {
        cancelled = true;
      }
    })();

    return () => {
      cancelled = true;
      dispose?.();
    };
  }, []);

  return <div ref={mountRef} className="jc-stage" aria-hidden="true" />;
}
