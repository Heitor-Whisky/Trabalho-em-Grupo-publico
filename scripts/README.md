# Scripts auxiliares

O programa genérico é executado por `python -m marketdata`, usando os serviços em `marketdata/`. Os scripts abaixo incluem rodadas históricas com caminhos e saídas específicos; não compõem uma fila a executar. Não confundir seus nomes `finalize`/`run` com a receita vigente.

Para a v5, use [os comandos atuais](../data/audits/flexibilidade_fundamentos_B_20260926/LEIA_ME.md). Caminhos originais dos scripts foram mantidos para preservar imports e referências de relatórios.

| Arquivo | Classificação de uso |
|---|---|
| [apply_scale_review.py](apply_scale_review.py) | Auxiliar específico: conferir entrada, saída e relatório antes de executar |
| [audit_panel_basis.py](audit_panel_basis.py) | Auxiliar específico: conferir entrada, saída e relatório antes de executar |
| [audit_round8_cotahist.py](audit_round8_cotahist.py) | Rodada histórica explícita |
| [build_readable_indicator_catalog.py](build_readable_indicator_catalog.py) | Auxiliar específico: conferir entrada, saída e relatório antes de executar |
| [build_round5_report.py](build_round5_report.py) | Rodada histórica explícita |
| [build_round6_report.py](build_round6_report.py) | Rodada histórica explícita |
| [close_policy_evidence.py](close_policy_evidence.py) | Auxiliar específico: conferir entrada, saída e relatório antes de executar |
| [comparative_impact.py](comparative_impact.py) | Auxiliar específico: conferir entrada, saída e relatório antes de executar |
| [compare_comparability_policies.py](compare_comparability_policies.py) | Auxiliar específico: conferir entrada, saída e relatório antes de executar |
| [configure_round10.py](configure_round10.py) | Rodada histórica explícita |
| [configure_round9.py](configure_round9.py) | Rodada histórica explícita |
| [document_candidate.py](document_candidate.py) | Auxiliar específico: conferir entrada, saída e relatório antes de executar |
| [document_panel_basis.py](document_panel_basis.py) | Auxiliar específico: conferir entrada, saída e relatório antes de executar |
| [document_policy_closure.py](document_policy_closure.py) | Auxiliar específico: conferir entrada, saída e relatório antes de executar |
| [document_policy_comparison.py](document_policy_comparison.py) | Auxiliar específico: conferir entrada, saída e relatório antes de executar |
| [finalize_candidate.py](finalize_candidate.py) | Auxiliar específico: conferir entrada, saída e relatório antes de executar |
| [finalize_comparative_fixes.py](finalize_comparative_fixes.py) | Auxiliar específico: conferir entrada, saída e relatório antes de executar |
| [finalize_evidence_closure.py](finalize_evidence_closure.py) | Auxiliar específico: conferir entrada, saída e relatório antes de executar |
| [finalize_policy_manifest.py](finalize_policy_manifest.py) | Auxiliar específico: conferir entrada, saída e relatório antes de executar |
| [finalize_round10.py](finalize_round10.py) | Rodada histórica explícita |
| [finish_panel_basis.py](finish_panel_basis.py) | Auxiliar específico: conferir entrada, saída e relatório antes de executar |
| [finish_round6.py](finish_round6.py) | Rodada histórica explícita |
| [finish_round7.py](finish_round7.py) | Rodada histórica explícita |
| [investigate_account_controls.py](investigate_account_controls.py) | Auxiliar específico: conferir entrada, saída e relatório antes de executar |
| [measure_comparability_scope.py](measure_comparability_scope.py) | Auxiliar específico: conferir entrada, saída e relatório antes de executar |
| [measure_indicator_context_impact.py](measure_indicator_context_impact.py) | Auxiliar específico: conferir entrada, saída e relatório antes de executar |
| [package_account_controls.py](package_account_controls.py) | Auxiliar específico: conferir entrada, saída e relatório antes de executar |
| [package_candidate.py](package_candidate.py) | Auxiliar específico: conferir entrada, saída e relatório antes de executar |
| [package_scale_review.py](package_scale_review.py) | Auxiliar específico: conferir entrada, saída e relatório antes de executar |
| [panel_basis_excel.mjs](panel_basis_excel.mjs) | Auxiliar específico: conferir entrada, saída e relatório antes de executar |
| [pilot_documentary_compatibility.py](pilot_documentary_compatibility.py) | Auxiliar específico: conferir entrada, saída e relatório antes de executar |
| [prepare_account_controls.py](prepare_account_controls.py) | Auxiliar específico: conferir entrada, saída e relatório antes de executar |
| [probe_round6_sources.py](probe_round6_sources.py) | Rodada histórica explícita |
| [probe_round8.py](probe_round8.py) | Rodada histórica explícita |
| [read_control_evidence.py](read_control_evidence.py) | Auxiliar específico: conferir entrada, saída e relatório antes de executar |
| [rebuild_panel_basis.py](rebuild_panel_basis.py) | Auxiliar específico: conferir entrada, saída e relatório antes de executar |
| [render_documented_saved.mjs](render_documented_saved.mjs) | Auxiliar específico: conferir entrada, saída e relatório antes de executar |
| [report_policy_evaluation.py](report_policy_evaluation.py) | Auxiliar específico: conferir entrada, saída e relatório antes de executar |
| [review_coverage_pilot.py](review_coverage_pilot.py) | Auxiliar específico: conferir entrada, saída e relatório antes de executar |
| [review_round7_precision.py](review_round7_precision.py) | Rodada histórica explícita |
| [review_scale_documents.py](review_scale_documents.py) | Auxiliar específico: conferir entrada, saída e relatório antes de executar |
| [review_ttm_pilot.py](review_ttm_pilot.py) | Auxiliar específico: conferir entrada, saída e relatório antes de executar |
| [round10_coverage.py](round10_coverage.py) | Rodada histórica explícita |
| [round10_diagnose.py](round10_diagnose.py) | Rodada histórica explícita |
| [round10_source_presence.py](round10_source_presence.py) | Rodada histórica explícita |
| [round4_audit.py](round4_audit.py) | Rodada histórica explícita |
| [round4_report.py](round4_report.py) | Rodada histórica explícita |
| [round8_event_evidence.py](round8_event_evidence.py) | Rodada histórica explícita |
| [round8_liquidity.py](round8_liquidity.py) | Rodada histórica explícita |
| [round9_coverage.py](round9_coverage.py) | Rodada histórica explícita |
| [round9_events.py](round9_events.py) | Rodada histórica explícita |
| [round9_market.py](round9_market.py) | Rodada histórica explícita |
| [round9_read_pdfs.py](round9_read_pdfs.py) | Rodada histórica explícita |
| [round9_sources.py](round9_sources.py) | Rodada histórica explícita |
| [run_round10.py](run_round10.py) | Rodada histórica explícita |
| [run_round7.py](run_round7.py) | Rodada histórica explícita |
| [seal_coverage_review.py](seal_coverage_review.py) | Auxiliar específico: conferir entrada, saída e relatório antes de executar |
| [seal_round8.py](seal_round8.py) | Rodada histórica explícita |
| [seal_round9.py](seal_round9.py) | Rodada histórica explícita |
| [smoke_panel_basis_ui.py](smoke_panel_basis_ui.py) | Auxiliar específico: conferir entrada, saída e relatório antes de executar |
| [validate_account_controls_ui.py](validate_account_controls_ui.py) | Auxiliar específico: conferir entrada, saída e relatório antes de executar |
| [validate_comparative_fixes.py](validate_comparative_fixes.py) | Auxiliar específico: conferir entrada, saída e relatório antes de executar |
| [validate_coverage_evidence.py](validate_coverage_evidence.py) | Auxiliar específico: conferir entrada, saída e relatório antes de executar |
| [validate_local_data.py](validate_local_data.py) | Auxiliar específico: conferir entrada, saída e relatório antes de executar |
| [validate_round10_export.py](validate_round10_export.py) | Rodada histórica explícita |
| [validate_round10_pilot.py](validate_round10_pilot.py) | Rodada histórica explícita |
| [validate_round6_pilot.py](validate_round6_pilot.py) | Rodada histórica explícita |
| [validate_round7_pilot.py](validate_round7_pilot.py) | Rodada histórica explícita |
| [validate_round9_pilot.py](validate_round9_pilot.py) | Rodada histórica explícita |
| [verify_account_panel.py](verify_account_panel.py) | Auxiliar específico: conferir entrada, saída e relatório antes de executar |
| [verify_account_source_rows.py](verify_account_source_rows.py) | Auxiliar específico: conferir entrada, saída e relatório antes de executar |
| [verify_candidate_samples.py](verify_candidate_samples.py) | Auxiliar específico: conferir entrada, saída e relatório antes de executar |
| [verify_closure_interfaces.py](verify_closure_interfaces.py) | Auxiliar específico: conferir entrada, saída e relatório antes de executar |
| [verify_comparative_real_routes.py](verify_comparative_real_routes.py) | Auxiliar específico: conferir entrada, saída e relatório antes de executar |
| [verify_documented_workbook.py](verify_documented_workbook.py) | Auxiliar específico: conferir entrada, saída e relatório antes de executar |
| [verify_evidence_closure.py](verify_evidence_closure.py) | Auxiliar específico: conferir entrada, saída e relatório antes de executar |
| [verify_gpa_public_routes.py](verify_gpa_public_routes.py) | Auxiliar específico: conferir entrada, saída e relatório antes de executar |
| [verify_panel_basis.py](verify_panel_basis.py) | Auxiliar específico: conferir entrada, saída e relatório antes de executar |
| [verify_panel_basis_excel.py](verify_panel_basis_excel.py) | Auxiliar específico: conferir entrada, saída e relatório antes de executar |
| [verify_policy_samples.py](verify_policy_samples.py) | Auxiliar específico: conferir entrada, saída e relatório antes de executar |
| [verify_round10_resume.py](verify_round10_resume.py) | Rodada histórica explícita |
| [verify_yahoo_local_diagnostics.py](verify_yahoo_local_diagnostics.py) | Auxiliar específico: conferir entrada, saída e relatório antes de executar |
