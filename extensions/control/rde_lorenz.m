function rde_lorenz(requestPath)
% Build, save, reopen, and run an editable Simulink Lorenz benchmark.
request = jsondecode(fileread(requestPath));
solver = string(request.decisions.solver);
steps = request.decisions.steps;
assert(any(solver == ["ode1", "ode2", "ode4"]), "Unsupported fixed-step solver");
validateattributes(steps, {'numeric'}, {'scalar', 'integer', '>=', 50, '<=', 8000});

benchmark = jsondecode(fileread('benchmark.json'));
stopTime = benchmark.stop_model_time;
stepSize = stopTime / steps;
initial = benchmark.initial_state;
sigma = benchmark.sigma;
rho = benchmark.rho;
beta = benchmark.beta_numerator / benchmark.beta_denominator;
model = 'rde_lorenz_benchmark';
if bdIsLoaded(model) || isfile([model '.slx'])
    error('rde:existingModel', 'Run in an empty branch folder. The benchmark model already exists or is loaded.');
end
load_system('simulink');
new_system(model);
cleanupModel = onCleanup(@() closeBenchmark(model));
set_param(model, 'Creator', 'Research Decision Engine', 'ModifiedByFormat', 'Research Decision Engine');
set_param(model, 'SolverType', 'Fixed-step', 'Solver', char(solver), ...
    'FixedStep', num2str(stepSize, 17), 'StopTime', num2str(stopTime), ...
    'ReturnWorkspaceOutputs', 'on', 'SaveTime', 'off');

add_block('simulink/Continuous/Integrator', [model '/X'], ...
    'InitialCondition', num2str(initial(1)), 'Position', [520, 40, 550, 70]);
add_block('simulink/Continuous/Integrator', [model '/Y'], ...
    'InitialCondition', num2str(initial(2)), 'Position', [520, 155, 550, 185]);
add_block('simulink/Continuous/Integrator', [model '/Z'], ...
    'InitialCondition', num2str(initial(3)), 'Position', [520, 275, 550, 305]);

% dX = sigma*(Y-X), dY = X*(rho-Z)-Y, dZ = X*Y-beta*Z.
add_block('simulink/Math Operations/Sum', [model '/Y minus X'], ...
    'Inputs', '+-', 'Position', [240, 35, 265, 70]);
add_block('simulink/Math Operations/Gain', [model '/sigma'], ...
    'Gain', num2str(sigma), 'Position', [340, 39, 380, 68]);
add_block('simulink/Sources/Constant', [model '/rho'], ...
    'Value', num2str(rho), 'Position', [35, 107, 75, 132]);
add_block('simulink/Math Operations/Sum', [model '/rho minus Z'], ...
    'Inputs', '+-', 'Position', [125, 115, 150, 150]);
add_block('simulink/Math Operations/Product', [model '/X times rho minus Z'], ...
    'Inputs', '**', 'Position', [240, 130, 270, 170]);
add_block('simulink/Math Operations/Sum', [model '/dY'], ...
    'Inputs', '+-', 'Position', [420, 150, 445, 190]);
add_block('simulink/Math Operations/Product', [model '/X times Y'], ...
    'Inputs', '**', 'Position', [240, 230, 270, 270]);
add_block('simulink/Math Operations/Gain', [model '/beta'], ...
    'Gain', sprintf('%d/%d', benchmark.beta_numerator, benchmark.beta_denominator), ...
    'Position', [240, 306, 278, 334]);
add_block('simulink/Math Operations/Sum', [model '/dZ'], ...
    'Inputs', '+-', 'Position', [420, 269, 445, 309]);
add_block('simulink/Signal Routing/Mux', [model '/XYZ'], ...
    'Inputs', '3', 'Position', [665, 117, 670, 226]);
add_block('simulink/Sinks/To Workspace', [model '/State history'], ...
    'VariableName', 'stateHistory', 'SaveFormat', 'Timeseries', 'Position', [748, 151, 838, 192]);

links = {
    'Y/1', 'Y minus X/1'; 'X/1', 'Y minus X/2'; 'Y minus X/1', 'sigma/1'; 'sigma/1', 'X/1';
    'rho/1', 'rho minus Z/1'; 'Z/1', 'rho minus Z/2';
    'X/1', 'X times rho minus Z/1'; 'rho minus Z/1', 'X times rho minus Z/2';
    'X times rho minus Z/1', 'dY/1'; 'Y/1', 'dY/2'; 'dY/1', 'Y/1';
    'X/1', 'X times Y/1'; 'Y/1', 'X times Y/2'; 'Z/1', 'beta/1';
    'X times Y/1', 'dZ/1'; 'beta/1', 'dZ/2'; 'dZ/1', 'Z/1';
    'X/1', 'XYZ/1'; 'Y/1', 'XYZ/2'; 'Z/1', 'XYZ/3'; 'XYZ/1', 'State history/1'};
for k = 1:size(links, 1)
    add_line(model, links{k, 1}, links{k, 2}, 'autorouting', 'on');
end
save_system(model, fullfile(pwd, [model '.slx']));
close_system(model, 0);
load_system(fullfile(pwd, [model '.slx']));
assert(string(get_param(model, 'Solver')) == solver, 'Saved model has the wrong solver');
assert(str2double(get_param(model, 'FixedStep')) == stepSize, 'Saved model has the wrong step');
simTimer = tic;
output = sim(model);
simSeconds = toc(simTimer);
stateHistory = output.get('stateHistory');
t = stateHistory.Time(:);
state = stateHistory.Data;
assert(isequal(size(state), [steps + 1, 3]), 'Unexpected state log dimensions');
assert(max(abs(t - linspace(0, stopTime, steps + 1)')) < 1e-12, 'Unexpected sampling grid');
assert(all(isfinite(state), 'all'), 'Simulink state contains nonfinite values');
assert(isequal(state(1, :)', initial), 'Simulink altered the initial condition');

% Continuous references are evaluated at the exact logged Simulink times.
rhs = @(~, s) [sigma*(s(2)-s(1)); s(1)*(rho-s(3))-s(2); s(1)*s(2)-beta*s(3)];
options = odeset('RelTol', 1e-12, 'AbsTol', 1e-13, 'MaxStep', 0.01);
reference = deval(ode113(rhs, [0, stopTime], initial, options), t)';
crossCheck = deval(ode45(rhs, [0, stopTime], initial, options), t)';
referenceSpread = max(vecnorm(reference - crossCheck, 2, 2));
assert(referenceSpread < 1e-8, 'Tight-tolerance reference solvers disagree');
stateError = vecnorm(state - reference, 2, 2);
history = array2table([t, state, reference, stateError], 'VariableNames', ...
    {'t_model', 'x', 'y', 'z', 'x_ref', 'y_ref', 'z_ref', 'state_error_l2'});
writetable(history, 'trajectory.csv');
save('trajectory.mat', 't', 'state', 'reference', 'crossCheck', 'stateError', ...
    'solver', 'stepSize', 'steps', 'initial', 'sigma', 'rho', 'beta');

fig = figure('Visible', 'off', 'Color', 'w', 'Position', [100, 100, 960, 660]);
cleanupFigure = onCleanup(@() close(fig));
tile = tiledlayout(fig, 2, 1, 'TileSpacing', 'compact');
title(tile, sprintf('Lorenz numerical trajectory | %s | step %.4g', solver, stepSize));
ax = nexttile(tile);
lineActual = plot(ax, t, state(:, 1), '-', 'LineWidth', 1.7);
hold(ax, 'on');
lineReference = plot(ax, t, reference(:, 1), '--', 'LineWidth', 1.5);
ylabel(ax, 'x (dimensionless)');
legend(ax, [lineActual, lineReference], {'Simulink', 'MATLAB ode113 reference'}, 'Location', 'best');
grid(ax, 'on');
ax = nexttile(tile);
semilogy(ax, t, max(stateError, eps), '-', 'LineWidth', 1.7);
xlabel(ax, 'Model time (dimensionless)');
ylabel(ax, 'L2 state error');
grid(ax, 'on');
savefig(fig, 'lorenz.fig');
exportgraphics(fig, 'lorenz.png', 'Resolution', 140);

stages = 1 + (solver == "ode2") + 3 * (solver == "ode4");
metrics = struct('endpoint_error_l2', stateError(end), ...
    'max_error_l2', max(stateError), 'reference_spread_l2', referenceSpread, ...
    'nominal_rhs_evaluations', stages * steps, 'steps', steps, 'step_model', stepSize);
limits = {'Numerical agreement on this fixed short-horizon initial-value problem only.', ...
    'Atmospheric observations, later Lorenz trajectories and long-horizon predictability remain outside the study.', ...
    'Nominal RHS evaluations count fixed-step method stages, independently of Simulink logging and setup time.'};
findings = {sprintf('Simulink %s integrated %d steps; endpoint state error is %.9g.', solver, steps, stateError(end)), ...
    sprintf('MATLAB ode113 and ode45 references agreed to %.3g in state L2 on the logged time grid.', referenceSpread)};
scienceStatus = 'numerical_reference_comparison';
validation = struct('numerical', 'fixed-horizon comparison against cross-checked adaptive references', ...
    'physical', 'not assessed', 'reproduction', 'not attempted in this numerical decision branch', ...
    'hypothesis', 'evaluate solver and step effects across controlled branches');
evidence = struct;
evidence.endpoint_error_l2 = {'trajectory.csv', 'trajectory.mat'};
evidence.max_error_l2 = {'trajectory.csv', 'trajectory.mat'};
evidence.reference_spread_l2 = {'trajectory.mat'};
evidence.nominal_rhs_evaluations = {'rde_lorenz_benchmark.slx', 'request.json'};
evidence.steps = {'trajectory.csv', 'request.json'};
evidence.step_model = {'rde_lorenz_benchmark.slx', 'trajectory.csv'};
if solver == "ode2" && steps == benchmark.paper_steps
    paper = readtable('lorenz-table1.csv');
    paperStates = paper{:, {'x_printed', 'y_printed', 'z_printed'}};
    computed = fix(10 * state(paper.iteration + 1, :));
    difference = computed - paperStates;
    names = {'iteration', 'x_printed', 'y_printed', 'z_printed', ...
        'x_computed', 'y_computed', 'z_computed', 'dx', 'dy', 'dz'};
    writetable(array2table([paper.iteration, paperStates, computed, difference], ...
        'VariableNames', names), 'paper-table-check.csv');
    metrics.paper_components_matched = sum(difference == 0, 'all');
    metrics.paper_components_checked = numel(difference);
    metrics.paper_max_printed_component_delta = max(abs(difference), [], 'all');
    evidence.paper_components_matched = {'paper-table-check.csv'};
    evidence.paper_components_checked = {'paper-table-check.csv'};
    evidence.paper_max_printed_component_delta = {'paper-table-check.csv'};
    findings{end + 1} = sprintf('Table 1 printed values: %d of %d components match; max integer difference is %d.', ...
        metrics.paper_components_matched, metrics.paper_components_checked, metrics.paper_max_printed_component_delta);
    scienceStatus = 'published_table_comparison';
    validation.reproduction = 'published Table 1 comparison with reported discrepancies';
    if all(difference == 0, 'all')
        scienceStatus = 'published_table_reproduced_at_printed_precision';
        validation.reproduction = 'all published Table 1 components reproduced at printed precision';
    end
end
simulinkVersion = ver('simulink');
environment = struct('matlab', version, 'release', version('-release'), 'simulink', simulinkVersion.Version, ...
    'architecture', computer, 'simulation_seconds', simSeconds);
writeJson('environment.json', environment);
result = struct('metrics', metrics, 'scientific_status', scienceStatus, ...
    'findings', {findings}, 'limitations', {limits}, 'evidence', evidence, 'validation', validation);
result.software = [struct('name', 'MATLAB', 'version', version), ...
    struct('name', 'Simulink', 'version', simulinkVersion.Version)];
writeJson('result.json', result);
fprintf('RDE_NATIVE_LORENZ %s %s steps=%d endpoint_error=%.17g reference_spread=%.17g\n', ...
    version('-release'), solver, steps, stateError(end), referenceSpread);
end

function closeBenchmark(model)
if bdIsLoaded(model)
    close_system(model, 0);
end
end

function writeJson(file, payload)
fid = fopen(file, 'w', 'n', 'UTF-8');
assert(fid >= 0, 'Cannot open %s', file);
cleanup = onCleanup(@() fclose(fid));
fprintf(fid, '%s\n', jsonencode(payload, 'PrettyPrint', true));
end
