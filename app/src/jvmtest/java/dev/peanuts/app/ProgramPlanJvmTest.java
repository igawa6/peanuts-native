package dev.peanuts.app;

/**
 * ProgramPlan without Android: a queued program n of a .nup and the Prepare flow. AArch32 code work needs a pack made on a computer; a fitting pack is
 * adopted; an A64 program keeps the old path. dm/tools/tests/test_android_program_switch.py runs it.
 */
public final class ProgramPlanJvmTest {
    static void check(boolean ok, String what) {
        if (!ok) throw new AssertionError(what);
    }

    public static void main(String[] a) {
        check(ProgramPlan.queue(true, false, false) == ProgramPlan.BUILD, "queue: A64 is built");
        check(ProgramPlan.queue(true, false, true) == ProgramPlan.BUILD, "queue: A64 with a pack keeps the old path");
        check(ProgramPlan.queue(true, true, false) == ProgramPlan.EXTERNAL, "queue: A32 without a pack needs a computer pack");
        check(ProgramPlan.queue(true, true, true) == ProgramPlan.NONE, "queue: A32 with a pack has nothing to queue");
        check(ProgramPlan.queue(false, true, false) == ProgramPlan.NONE, "queue: a refused program is not queued");

        check(ProgramPlan.prepare(false, false, false, false) == ProgramPlan.BUILD, "prepare: A64 with no pack builds");
        check(ProgramPlan.prepare(false, true, false, false) == ProgramPlan.ADOPT, "prepare: A64 with a fitting pack adopts");
        check(ProgramPlan.prepare(true, true, false, false) == ProgramPlan.ADOPT, "prepare: A32 with a fitting pack adopts");
        check(ProgramPlan.prepare(true, true, true, false) == ProgramPlan.EXTERNAL, "prepare: A32 code work needs a computer");
        check(ProgramPlan.prepare(true, false, false, false) == ProgramPlan.EXTERNAL, "prepare: A32 without a pack needs a computer");
        check(ProgramPlan.prepare(true, true, false, true) == ProgramPlan.ADOPT, "prepare: a fitting A32 pack wins over an old job");
        check(ProgramPlan.prepare(true, true, true, true) == ProgramPlan.EXTERNAL, "prepare: an old A32 job that needs code work is refused");
    }
}