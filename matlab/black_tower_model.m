% D3M13N CAPSULECRAFT — Black Tower 3D resource model / blueprint
% Attribution: Erik Ivan Rivera, DBA D3M13N CAPSULECRAFT.
% Requires MATLAB (not run in CI). Renders the black tapered tower with
% red vertical stripe, antenna/lightning rod, pulsating red beacon,
% zenith axis, 7 mirror-tunnel tier rings, shadow-realm endpoint nodes,
% and the tomspace expandable capsule on a black background.
% Saves black_tower.png beside this script. SIMULATED model only:
% no live OTA/carrier/satellite feed. external_actions_enabled = false.

clear; clc; close all;
fig = figure('Color', 'k', 'Position', [100 100 1100 800]);
ax = axes('Color', 'k'); hold(ax, 'on'); axis(ax, 'equal'); axis(ax, 'off');
set(ax, 'XColor', 'k', 'YColor', 'k', 'ZColor', 'k');
view(ax, 38, 18);

% --- Black tapered tower body ---
theta = linspace(0, 2*pi, 64);
zLevels = linspace(0, 16, 24);
[TH, Z] = meshgrid(theta, zLevels);
R = 2.6 - (2.6 - 1.1) * (Z / 16);
surf(ax, R .* cos(TH), R .* sin(TH), Z, ...
     'FaceColor', [0.02 0.02 0.03], 'EdgeColor', 'none', ...
     'FaceLighting', 'gouraud');
light(ax, 'Position', [18 -12 26], 'Style', 'local');

% --- Red vertical stripe (front face) ---
stripeZ = linspace(0.2, 15.8, 60);
stripeR = 2.6 - (2.6 - 1.1) * (stripeZ / 16) + 0.03;
plot3(ax, zeros(size(stripeZ)), stripeR, stripeZ, ...
      'Color', [1 0.07 0.13], 'LineWidth', 5);

% --- Antenna / lightning rod + zenith axis ---
plot3(ax, [0 0], [0 0], [16 21], 'Color', [0.25 0.25 0.3], 'LineWidth', 2.5);
plot3(ax, [0 0], [0 0], [-6 30], 'Color', [0 0.94 1], 'LineWidth', 0.8, ...
      'LineStyle', '--');

% --- 7 mirror-tunnel tier rings ---
tiers = {'symbolic','dialect','compiler_ir','source_script', ...
         'binary','unicode','carrier_frame'};
for i = 1:numel(tiers)
    r = 4.2 + (i - 1) * 0.85;
    z = 1.6 + (i - 1) * 2.1;
    c = [1 0.27 0.33]; if mod(i, 2) == 0, c = [0 0.94 1]; end
    plot3(ax, r * cos(theta), r * sin(theta), z * ones(size(theta)), ...
          'Color', c, 'LineWidth', 1.2);
    text(ax, r, 0, z + 0.35, tiers{i}, 'Color', c, 'FontSize', 8, ...
         'FontName', 'Courier New');
end

% --- Shadow-realm endpoint nodes (lightning-rod radar complexes) ---
realms = {'CELESTIAL','NOCTURNAL','INFERNAL','ETERNAL','AMPHIBIAN-FLY'};
realmColors = [1 0.91 0.66; 0.27 0.4 1; 1 0.2 0; 1 1 1; 0.2 1 0.6];
for i = 1:numel(realms)
    a = (i - 1) * 2 * pi / numel(realms);
    x = 10.5 * cos(a); y = 10.5 * sin(a); z = 6 + 1.4 * sin(i);
    scatter3(ax, x, y, z, 220, realmColors(i, :), 'filled', 'd');
    plot3(ax, [x x], [y y], [z z + 1.8], 'Color', [1 0.13 0.2], ...
          'LineWidth', 1.5);
    text(ax, x, y, z + 2.2, realms{i}, 'Color', realmColors(i, :), ...
         'FontSize', 8, 'FontName', 'Courier New', ...
         'HorizontalAlignment', 'center');
end

% --- Tomspace station expandable capsule (detached, side-attached) ---
[sx, sy, sz] = sphere(36);
surf(ax, 11 + 1.5 * sx, -4 + 1.5 * sy, 13 + 1.5 * sz, ...
     'FaceColor', [0.04 0.04 0.08], 'EdgeColor', [1 0.67 0], ...
     'EdgeAlpha', 0.25);
text(ax, 11, -4, 15.4, 'TOMSPACE', 'Color', [1 0.67 0], 'FontSize', 9, ...
     'FontName', 'Courier New', 'HorizontalAlignment', 'center');

% --- Stars ---
scatter3(ax, (rand(500,1)-.5)*90, (rand(500,1)-.5)*90, rand(500,1)*38-4, ...
         4, [0.53 0.6 0.73], 'filled');

title(ax, 'D3M13N CAPSULECRAFT // BLACK TOWER (SIMULATED)', ...
      'Color', 'w', 'FontName', 'Courier New', 'FontSize', 14);
xlim(ax, [-16 16]); ylim(ax, [-16 16]); zlim(ax, [-4 26]);

% --- Pulsating red beacon (intermittent double-blink) ---
beacon = scatter3(ax, 0, 0, 21, 420, [1 0.13 0.2], 'filled');
for frame = 1:48
    phase = mod(frame / 12, 2.4);
    pulse = max(0, sin(phase * pi)) * (phase < 1.2) + ...
            0.25 * max(0, sin(phase * pi)) * (phase >= 1.2);
    set(beacon, 'SizeData', 180 + 700 * pulse);
    drawnow; pause(0.08);
end

outPng = fullfile(fileparts(mfilename('fullpath')), 'black_tower.png');
exportgraphics(fig, outPng, 'BackgroundColor', 'black', 'Resolution', 200);
fprintf('Saved %s (SIMULATED model; external_actions_enabled=false)\n', outPng);
