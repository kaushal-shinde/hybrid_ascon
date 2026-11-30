"""Explicit per-core initialization boundaries; instrument generated copies only."""
INITIALIZATION = {
 'ascon': ('fsm == S_IDLE && start', 'fsm == S_WAIT', 'State load, p12, and initial key injection; before any AD/message block'),
 'sipcon64': ('fsm == S_IDLE && start', 'fsm == S_WAIT', 'State load, p10, and initial key injection; before any AD/message block'),
 'tinyjambu': ("fsm == S_PDI_NDATA && pdi_valid && wcnt == 2'd2", 'fsm == S_PDI_AHDR', 'Last nonce word, key mixing, and three nonce-absorption iterations'),
 'xoodyak': ("fsm == S_PDI_NDATA && pdi_valid && lane_idx == 4'd3", 'fsm == S_PDI_AHDR', 'Last nonce word and initial Down(K || nonce || IDLen); no Xoodoo permutation in this setup phase'),
 'giftcofb': ("fsm == S_PDI_NDATA && pdi_valid && wcnt == 2'd3", 'fsm == S_PDI_AHDR', 'Last nonce word, initial GIFT encryption and offset setup'),
 'grain': ("fsm == S_PDI_NDATA && pdi_valid && wcnt == 2'd2", 'fsm == S_PDI_AHDR', 'Last nonce word, state setup, initialization, key injection, accumulator and shift-register fill'),
 'sparkle': ("fsm == S_PDI_NDATA && pdi_valid && ncnt == 3'd7", 'fsm == S_PDI_AHDR', 'Last nonce word and initial eleven-step SPARKLE permutation'),
 'elephant': ("fsm == S_PDI_NDATA && pdi_valid && wcnt == 2'd2", 'fsm == S_PDI_AHDR', 'Last nonce word, expanded-key Spongent permutation and initial mask setup'),
 'isap': ("fsm == S_PDI_NDATA && pdi_valid && wcnt == 2'd3", 'fsm == S_PDI_AHDR', 'Last nonce word and initial nonce-based MAC-state permutation; excludes later key-dependent rekeying'),
 'photonbeetle': ("fsm == S_PDI_NDATA && pdi_valid && wcnt == 2'd3", 'fsm == S_PDI_AHDR', 'Last nonce handoff and nonce/key state concatenation; no PHOTON permutation before AD in this core'),
 'romulus': ("fsm == S_PDI_NDATA && pdi_valid && wcnt == 2'd3", 'fsm == S_PDI_AHDR', 'Last nonce handoff, zero-state and counter setup; excludes later AD-dependent SKINNY calls'),
}

POST_INIT_HOLD_CYCLES=65536


def instrument(name, source):
    begin,end,_=INITIALIZATION[name]
    declaration=source.index('(',source.index('module '))
    source=source[:declaration+1]+'\n    output wire init_trace,'+source[declaration+1:]
    reset='!rst_n' if name in ('ascon','sipcon64') else 'rst'
    monitor=f'''
  // Experiment-only observation output. Original datapath and FSM are unchanged.
  reg dataset_init_active;
  wire dataset_init_begin = ({begin});
  wire dataset_init_end = ({end});
  assign init_trace = !({reset}) && !dataset_init_end &&
                      (dataset_init_begin || dataset_init_active);
  always @(posedge clk) begin
    if ({reset}) dataset_init_active <= 1'b0;
    else if (dataset_init_begin) dataset_init_active <= 1'b1;
    else if (dataset_init_end) dataset_init_active <= 1'b0;
  end
'''
    at=source.rindex('endmodule')
    return source[:at]+monitor+source[at:]
