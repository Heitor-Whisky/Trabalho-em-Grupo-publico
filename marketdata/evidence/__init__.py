"""Evidence themes of the research reviews (E## folders): primary sources with sha256, text extraction and the verifier contract.

Before this package each theme copied its own listar_ipe.py, baixar_documentos.py, baixar_lote.py and extrair_textos.py (about 32
copies) and the correction builders read verificacao.json by convention. The pieces shared by every theme:
- sources.SourceRegistry: downloads (CVM IPE archives, RAD/ENET documents, any public URL) kept under fontes/ with url, sha256,
  bytes, content type checked from the bytes, consultation date and availability date, in fontes.json; re-verifiable;
- texts.extract_texts: pdftotext -layout of every registered PDF into textos/, after re-checking the sha256;
- verification.load_verification / check_verification: the contract of verificacao.json (tema, verificador, data, itens with id,
  veredito, decisao_final, valor_final, motivo) and the rule that a correction enters only with veredito "confirmado".
The IPE index itself is read by marketdata.services.cvm_event_catalog.
"""
