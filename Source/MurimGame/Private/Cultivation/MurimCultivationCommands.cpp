#include "CoreMinimal.h"

#if !UE_BUILD_SHIPPING

#include "Cultivation/MurimCultivationSubsystem.h"
#include "Engine/World.h"
#include "HAL/IConsoleManager.h"

namespace MurimCultivationCommands
{
const FString DefaultSlot = TEXT("Cultivation");

template <typename TValue> struct TNamed
{
	const TCHAR* Name;
	TValue Value;
};

constexpr TNamed<EMurimCultivationPath> PathNames[] = {{TEXT("body"), EMurimCultivationPath::Body},
                                                       {TEXT("essence"), EMurimCultivationPath::Essence},
                                                       {TEXT("soul"), EMurimCultivationPath::Soul}};

constexpr TNamed<EMurimDaoDepth> DepthNames[] = {{TEXT("glimpse"), EMurimDaoDepth::Glimpse},
                                                 {TEXT("understanding"), EMurimDaoDepth::Understanding},
                                                 {TEXT("embodiment"), EMurimDaoDepth::Embodiment},
                                                 {TEXT("domain"), EMurimDaoDepth::Domain},
                                                 {TEXT("unity"), EMurimDaoDepth::Unity}};

constexpr TNamed<EMurimTrialOutcome> OutcomeNames[] = {{TEXT("success"), EMurimTrialOutcome::Success},
                                                       {TEXT("failure"), EMurimTrialOutcome::Failure},
                                                       {TEXT("overstrain"), EMurimTrialOutcome::Overstrain}};

constexpr TNamed<EMurimCultivationActivity> ActivityNames[] = {
    {TEXT("combat"), EMurimCultivationActivity::Combat},
    {TEXT("lull"), EMurimCultivationActivity::Lull},
    {TEXT("rest"), EMurimCultivationActivity::Rest},
    {TEXT("circulation"), EMurimCultivationActivity::Circulation},
    {TEXT("seclusion"), EMurimCultivationActivity::Seclusion},
    {TEXT("rehabilitation"), EMurimCultivationActivity::Rehabilitation},
    {TEXT("method"), EMurimCultivationActivity::MethodSeclusion},
    {TEXT("reflection"), EMurimCultivationActivity::Reflection}};

constexpr TNamed<EMurimCultivationSurroundings> SurroundingsNames[] = {
    {TEXT("ordinary"), EMurimCultivationSurroundings::Ordinary},
    {TEXT("favorable"), EMurimCultivationSurroundings::Favorable},
    {TEXT("thin"), EMurimCultivationSurroundings::Thin}};

constexpr TNamed<EMurimCultivationMethod> MethodNames[] = {
    {TEXT("riverpole"), EMurimCultivationMethod::RiverPoleLoadBreath},
    {TEXT("bellowsiron"), EMurimCultivationMethod::BellowsIronInnerFurnace},
    {TEXT("saltscour"), EMurimCultivationMethod::SaltScourBonePressure},
    {TEXT("lantern"), EMurimCultivationMethod::LanternSteadyingCurrent},
    {TEXT("sealedhearth"), EMurimCultivationMethod::SealedHearthCirculation},
    {TEXT("undertow"), EMurimCultivationMethod::UndertowSiphonVerse},
    {TEXT("bell"), EMurimCultivationMethod::BellThroughMarketListening},
    {TEXT("stoneanchor"), EMurimCultivationMethod::StoneAnchorMind},
    {TEXT("sunkenchasm"), EMurimCultivationMethod::SunkenChasmEchoWatch}};

constexpr TNamed<EMurimEvolutionCatalyst> CatalystNames[] = {
    {TEXT("waterfallstair"), EMurimEvolutionCatalyst::RedleafWaterfallStair},
    {TEXT("galepier"), EMurimEvolutionCatalyst::SaltwindGalePier},
    {TEXT("freezethaw"), EMurimEvolutionCatalyst::RimePeakFreezeThaw},
    {TEXT("chasmfooting"), EMurimEvolutionCatalyst::SunkenCourtChasmFooting},
    {TEXT("loadpoints"), EMurimEvolutionCatalyst::WidowsSpanLoadPoints},
    {TEXT("rockfall"), EMurimEvolutionCatalyst::ThreadPassRockfall},
    {TEXT("tidalcurrents"), EMurimEvolutionCatalyst::ShuangjinTidalCurrents},
    {TEXT("thermalspring"), EMurimEvolutionCatalyst::PeachValeThermalSpring},
    {TEXT("reflections"), EMurimEvolutionCatalyst::MirrorPoolsReflections},
    {TEXT("windshear"), EMurimEvolutionCatalyst::CloudstepWindShear},
    {TEXT("confluence"), EMurimEvolutionCatalyst::HeavensLockConfluence},
    {TEXT("upperstorms"), EMurimEvolutionCatalyst::RimePeakUpperStorms},
    {TEXT("duskmarket"), EMurimEvolutionCatalyst::LanternWardDuskMarket},
    {TEXT("woodmist"), EMurimEvolutionCatalyst::FoxgloveWoodMist},
    {TEXT("abbeyechoes"), EMurimEvolutionCatalyst::SnowmeltAbbeyEchoes},
    {TEXT("quietvaults"), EMurimEvolutionCatalyst::SunkenCourtQuietVaults},
    {TEXT("cityperception"), EMurimEvolutionCatalyst::CitywidePerception},
    {TEXT("tribulationcalm"), EMurimEvolutionCatalyst::TribulationCalm}};

constexpr TNamed<EMurimPublicRegard> RegardNames[] = {{TEXT("respected"), EMurimPublicRegard::Respected},
                                                      {TEXT("tolerated"), EMurimPublicRegard::Tolerated},
                                                      {TEXT("condemned"), EMurimPublicRegard::Condemned}};

template <typename TValue, int32 Count>
bool ParseName(const FString& Word, const TNamed<TValue> (&Names)[Count], TValue& OutValue)
{
	for (const TNamed<TValue>& Named : Names)
	{
		if (FCString::Stricmp(*Word, Named.Name) == 0)
		{
			OutValue = Named.Value;
			return true;
		}
	}
	return false;
}

template <typename TValue, int32 Count>
const TCHAR* GetName(TValue Value, const TNamed<TValue> (&Names)[Count], const TCHAR* Otherwise)
{
	for (const TNamed<TValue>& Named : Names)
	{
		if (Named.Value == Value)
		{
			return Named.Name;
		}
	}
	return Otherwise;
}

/** Every name of a table, as a usage line lists them. */
template <typename TValue, int32 Count> FString ListNames(const TNamed<TValue> (&Names)[Count])
{
	return FString::JoinBy(Names, TEXT("|"), [](const TNamed<TValue>& Named) { return Named.Name; });
}

const TCHAR* GetDepthName(EMurimDaoDepth Depth)
{
	return GetName(Depth, DepthNames, TEXT("none"));
}

/** Reading stops at the first odd character, so 12x and 1.5 would pass without the comparison. */
template <typename TWhole> bool ParseWhole(const FString& Word, TWhole& OutNumber)
{
	return LexTryParseString(OutNumber, *Word) && LexToString(OutNumber) == Word;
}

/** Plain decimals only. IsNumeric lets a lone sign or point through. */
bool ParseDecimal(const FString& Word, double& OutNumber)
{
	const bool bHasDigit = Word.GetCharArray().ContainsByPredicate([](TCHAR Letter) { return FChar::IsDigit(Letter); });
	return bHasDigit && Word.IsNumeric() && LexTryParseString(OutNumber, *Word);
}

const TCHAR* GetMethodName(EMurimCultivationMethod Method)
{
	const FMurimMethodEntry* Entry = MurimCultivation::FindMethod(Method);
	return Entry ? Entry->Name : TEXT("none");
}

FString DescribeChange(const FMurimCultivationPathState& State)
{
	if (const FMurimCatalystEntry* Catalyst = MurimCultivation::FindCatalyst(State.NextCatalyst))
	{
		return FString::Printf(TEXT("evolution by %s, %.2f hours left"),
		                       GetName(State.NextCatalyst, CatalystNames, TEXT("")), State.ChangeHoursLeft);
	}
	if (const FMurimMethodEntry* Method = MurimCultivation::FindMethod(State.NextMethod))
	{
		return FString::Printf(TEXT("switch to %s, %.2f hours left"), Method->Name, State.ChangeHoursLeft);
	}
	return TEXT("none");
}

/** Counts sessions for the ground where the cultivator stands, as Train does. */
void PrintPath(UMurimCultivationSubsystem& Cultivation, EMurimCultivationPath Path, FOutputDevice& Output)
{
	const FMurimCultivationModel& Model = Cultivation.GetModel();
	const FMurimCultivationRank Rank = Model.GetRank(Path);
	const FMurimBreakthroughPreview Preview = Model.PreviewBreakthrough(Path, Cultivation.GetSurroundings());
	const FString Stage =
	    Rank.IsTrained()
	        ? FString::Printf(TEXT(" %s, realm %d"), MurimCultivation::GetStageName(Rank.GetStage()), Rank.GetRealm())
	        : FString();
	Output.Logf(TEXT("%s: %s%s. Next step lacks %d sessions."), MurimCultivation::GetPathName(Path),
	            MurimCultivation::GetRealmName(Path, Rank.GetRealm()), *Stage,
	            Model.GetRemainingSessions(Path, Cultivation.GetSurroundings()));
	Output.Logf(TEXT("  Gate of realm %d: needs %s, shown %s. Trial under way: %d."), Preview.Destination.GetRealm(),
	            GetDepthName(Preview.RequiredDepth), GetDepthName(Preview.DemonstratedDepth),
	            Model.GetActiveTrial(Path));
	Output.Logf(TEXT("  Reserve: %.2f of %.2f. Drain: %.2f an hour. Injury: %.2f hours left."), Model.GetReserve(Path),
	            Model.GetReserveCapacity(Path), Model.GetDrainPerHour(Path), Model.GetInjuryHoursLeft(Path));
	Output.Logf(TEXT("  Method: %s. Sessions to attune: %d. Stagnation: %.2f."), GetMethodName(Model.GetMethod(Path)),
	            Model.GetReattunementLeft(Path), Model.GetStagnation(Path));
	Output.Logf(TEXT("  Change under way: %s."), *DescribeChange(Model.GetState().Paths[static_cast<int32>(Path)]));
}

void PrintMethod(const FMurimCultivationModel& Model, EMurimCultivationMethod Method, FOutputDevice& Output)
{
	const FMurimMethodEntry* Entry = MurimCultivation::FindMethod(Method);
	const FString Traits = FString::JoinBy(Model.GetMethodTraits(Method), TEXT(", "),
	                                       [](const FMurimMethodTrait& Trait)
	                                       {
		                                       const TCHAR* Nature = Trait.Nature == EMurimTraitNature::Sustained
		                                                                 ? TEXT("sustained")
		                                                                 : TEXT("burst");
		                                       return FString::Printf(TEXT("%s (%s)"), Trait.Name, Nature);
	                                       });
	Output.Logf(TEXT("%s: %s. Grade: %s. Style: %s. Traits: %s."), GetName(Method, MethodNames, TEXT("")), Entry->Name,
	            MurimCultivation::GetGradeName(Model.GetMethodGrade(Method)),
	            MurimCultivation::GetStyleName(Entry->Style), Traits.IsEmpty() ? TEXT("none") : *Traits);
}

void PrintCatalyst(EMurimEvolutionCatalyst Catalyst, FOutputDevice& Output)
{
	Output.Logf(TEXT("Met %s: %s."), GetName(Catalyst, CatalystNames, TEXT("")),
	            MurimCultivation::FindCatalyst(Catalyst)->Experience);
}

void PrintPreview(const FMurimMethodPreview& Preview, FOutputDevice& Output)
{
	Output.Logf(TEXT("Leads to: %s, grade %s. Seclusion: %.2f hours. Sessions to attune: %d."),
	            GetMethodName(Preview.Method), MurimCultivation::GetGradeName(Preview.Grade), Preview.SeclusionHours,
	            Preview.ReattunementSessions);
	Output.Logf(TEXT("  First session: %.3f. Once attuned: %.3f. Materials for a stage: %.2f."),
	            Preview.FirstTrainingRate, Preview.FullTrainingRate, Preview.MaterialsPerStage);
}

void PrintNeeds(TConstArrayView<TPair<bool, FString>> Needs, FOutputDevice& Output)
{
	for (const TPair<bool, FString>& Need : Needs)
	{
		if (Need.Key)
		{
			Output.Logf(TEXT("Missing: %s."), *Need.Value);
		}
	}
}

void PrintMissing(const FMurimMethodPreview& Preview, const TCHAR* Unknown, FOutputDevice& Output)
{
	const TPair<bool, FString> Needs[] = {
	    {Preview.bUnknown, Unknown},
	    {Preview.bNoMethod, TEXT("a practiced method on this path")},
	    {Preview.bAlreadyPracticed, TEXT("a method other than the practiced one")},
	    {Preview.bWrongGrade,
	     FString::Printf(TEXT("a practiced method one grade below %s"), MurimCultivation::GetGradeName(Preview.Grade))},
	    {Preview.bRealmTooLow, FString::Printf(TEXT("realm %d on this path"), Preview.RequiredRealm)},
	    {Preview.bChangeUnderWay, TEXT("the end of the change under way")},
	    {Preview.bTrialActive, TEXT("the end of the trial under way")}};
	PrintNeeds(Needs, Output);
}

void PrintMissing(UMurimCultivationSubsystem& Cultivation, EMurimCultivationPath Path, FOutputDevice& Output)
{
	const FMurimCultivationModel& Model = Cultivation.GetModel();
	const FMurimBreakthroughPreview Preview = Model.PreviewBreakthrough(Path, Cultivation.GetSurroundings());
	const TPair<bool, FString> Needs[] = {
	    {!Preview.bAtThreshold, TEXT("the threshold of a new realm")},
	    {Preview.bTrialActive, TEXT("the end of the trial under way")},
	    {Preview.bTrialsSpent,
	     FString::Printf(TEXT("a trial within the limit of %d for each path"), MurimCultivation::MaxTrials)},
	    {Preview.bInjured, FString::Printf(TEXT("%.2f hours of rehabilitation"), Model.GetInjuryHoursLeft(Path))},
	    {Preview.DemonstratedDepth < Preview.RequiredDepth,
	     FString::Printf(TEXT("a demonstration of %s"), GetDepthName(Preview.RequiredDepth))},
	    {Preview.MissingSessions > 0, FString::Printf(TEXT("%d sessions"), Preview.MissingSessions)}};
	PrintNeeds(Needs, Output);
}

// Each command returns false, before it changes anything, if its arguments cannot be read.
using FCommand = bool (*)(UMurimCultivationSubsystem&, const TArray<FString>&, FOutputDevice&);

bool Show(UMurimCultivationSubsystem& Cultivation, const TArray<FString>& Args, FOutputDevice& Output)
{
	if (!Args.IsEmpty())
	{
		return false;
	}
	for (const TNamed<EMurimCultivationPath>& Named : PathNames)
	{
		PrintPath(Cultivation, Named.Value, Output);
	}
	return true;
}

bool Train(UMurimCultivationSubsystem& Cultivation, const TArray<FString>& Args, FOutputDevice& Output)
{
	EMurimCultivationPath Path = EMurimCultivationPath::Body;
	int32 Sessions = 0;
	if (Args.Num() != 2 || !ParseName(Args[0], PathNames, Path) || !ParseWhole(Args[1], Sessions))
	{
		return false;
	}
	Output.Logf(TEXT("Used %d sessions."), Cultivation.Train(Path, Sessions));
	PrintPath(Cultivation, Path, Output);
	return true;
}

bool Prove(UMurimCultivationSubsystem& Cultivation, const TArray<FString>& Args, FOutputDevice& Output)
{
	EMurimCultivationPath Path = EMurimCultivationPath::Body;
	EMurimDaoDepth Depth = EMurimDaoDepth::None;
	if (Args.Num() != 2 || !ParseName(Args[0], PathNames, Path) || !ParseName(Args[1], DepthNames, Depth))
	{
		return false;
	}
	Cultivation.GetModel().RecordDemonstration(Path, Depth);
	PrintPath(Cultivation, Path, Output);
	return true;
}

bool Begin(UMurimCultivationSubsystem& Cultivation, const TArray<FString>& Args, FOutputDevice& Output)
{
	EMurimCultivationPath Path = EMurimCultivationPath::Body;
	if (Args.Num() != 1 || !ParseName(Args[0], PathNames, Path))
	{
		return false;
	}
	if (const int32 Trial = Cultivation.GetModel().BeginBreakthrough(Path))
	{
		Output.Logf(TEXT("Trial %d has begun."), Trial);
	}
	else
	{
		PrintMissing(Cultivation, Path, Output);
	}
	return true;
}

bool Resolve(UMurimCultivationSubsystem& Cultivation, const TArray<FString>& Args, FOutputDevice& Output)
{
	EMurimCultivationPath Path = EMurimCultivationPath::Body;
	EMurimTrialOutcome Outcome = EMurimTrialOutcome::Failure;
	if (Args.Num() != 2 || !ParseName(Args[0], PathNames, Path) || !ParseName(Args[1], OutcomeNames, Outcome))
	{
		return false;
	}
	FMurimCultivationModel& Model = Cultivation.GetModel();
	const bool bResolved = Model.ResolveBreakthrough(Path, Model.GetActiveTrial(Path), Outcome);
	Output.Log(bResolved ? TEXT("The trial has ended.") : TEXT("No trial is under way on this path."));
	PrintPath(Cultivation, Path, Output);
	return true;
}

bool Methods(UMurimCultivationSubsystem& Cultivation, const TArray<FString>& Args, FOutputDevice& Output)
{
	if (!Args.IsEmpty())
	{
		return false;
	}
	const FMurimCultivationModel& Model = Cultivation.GetModel();
	for (const TNamed<EMurimCultivationMethod>& Named : MethodNames)
	{
		if (Model.KnowsMethod(Named.Value))
		{
			PrintMethod(Model, Named.Value, Output);
		}
	}
	for (const TNamed<EMurimEvolutionCatalyst>& Named : CatalystNames)
	{
		if (Model.HasMetCatalyst(Named.Value))
		{
			PrintCatalyst(Named.Value, Output);
		}
	}
	Output.Logf(TEXT("Dao Heart: %.2f."), Model.GetDaoHeart());
	return true;
}

bool Learn(UMurimCultivationSubsystem& Cultivation, const TArray<FString>& Args, FOutputDevice& Output)
{
	EMurimCultivationMethod Method = EMurimCultivationMethod::None;
	if (Args.Num() != 1 || !ParseName(Args[0], MethodNames, Method))
	{
		return false;
	}
	Cultivation.GetModel().LearnMethod(Method);
	PrintMethod(Cultivation.GetModel(), Method, Output);
	return true;
}

bool Switch(UMurimCultivationSubsystem& Cultivation, const TArray<FString>& Args, FOutputDevice& Output)
{
	EMurimCultivationMethod Method = EMurimCultivationMethod::None;
	if (Args.Num() != 1 || !ParseName(Args[0], MethodNames, Method))
	{
		return false;
	}
	FMurimCultivationModel& Model = Cultivation.GetModel();
	const FMurimMethodPreview Preview = Model.PreviewSwitch(Method);
	if (Model.BeginSwitch(Method))
	{
		PrintPreview(Preview, Output);
		Output.Log(Preview.SeclusionHours > 0.0 ? TEXT("The switch has begun.") : TEXT("The method is practiced now."));
	}
	else
	{
		PrintMissing(Preview, TEXT("knowledge of this method"), Output);
	}
	return true;
}

bool Meet(UMurimCultivationSubsystem& Cultivation, const TArray<FString>& Args, FOutputDevice& Output)
{
	EMurimEvolutionCatalyst Catalyst = EMurimEvolutionCatalyst::None;
	if (Args.Num() != 1 || !ParseName(Args[0], CatalystNames, Catalyst))
	{
		return false;
	}
	Cultivation.GetModel().RecordCatalyst(Catalyst);
	PrintCatalyst(Catalyst, Output);
	return true;
}

bool Evolve(UMurimCultivationSubsystem& Cultivation, const TArray<FString>& Args, FOutputDevice& Output)
{
	EMurimEvolutionCatalyst Catalyst = EMurimEvolutionCatalyst::None;
	if (Args.Num() != 1 || !ParseName(Args[0], CatalystNames, Catalyst))
	{
		return false;
	}
	FMurimCultivationModel& Model = Cultivation.GetModel();
	const FMurimMethodPreview Preview = Model.PreviewEvolution(Catalyst);
	if (Model.BeginEvolution(Catalyst))
	{
		PrintPreview(Preview, Output);
		Output.Log(TEXT("The evolution has begun."));
	}
	else
	{
		PrintMissing(Preview, TEXT("a meeting with this catalyst"), Output);
	}
	return true;
}

bool Abandon(UMurimCultivationSubsystem& Cultivation, const TArray<FString>& Args, FOutputDevice& Output)
{
	EMurimCultivationPath Path = EMurimCultivationPath::Body;
	if (Args.Num() != 1 || !ParseName(Args[0], PathNames, Path))
	{
		return false;
	}
	Output.Log(Cultivation.GetModel().AbandonMethodChange(Path) ? TEXT("The change is abandoned.")
	                                                            : TEXT("No change is under way on this path."));
	return true;
}

bool Witness(UMurimCultivationSubsystem& Cultivation, const TArray<FString>& Args, FOutputDevice& Output)
{
	EMurimCultivationPath Path = EMurimCultivationPath::Body;
	if (Args.Num() != 1 || !ParseName(Args[0], PathNames, Path))
	{
		return false;
	}
	const FMurimPublicStanding Standing = Cultivation.ReportWitnessedPractice(Path);
	const bool bHarmless = Standing.WorstResidentHarm == EMurimResidentHarm::None;
	Output.Logf(TEXT("Regard: %s. Yamen heat: %.2f. Sect hostility: %.2f. Worst harm to a resident: %s."),
	            GetName(Standing.Regard, RegardNames, TEXT("")), Standing.YamenHeat, Standing.SectHostility,
	            bHarmless ? TEXT("none") : TEXT("incapacitated"));
	return true;
}

bool Activity(UMurimCultivationSubsystem& Cultivation, const TArray<FString>& Args, FOutputDevice& Output)
{
	EMurimCultivationActivity Chosen = EMurimCultivationActivity::Lull;
	EMurimCultivationPath Treated = EMurimCultivationPath::Body;
	if (Args.IsEmpty() || !ParseName(Args[0], ActivityNames, Chosen))
	{
		return false;
	}
	const bool bTreats =
	    Chosen == EMurimCultivationActivity::Rehabilitation || Chosen == EMurimCultivationActivity::MethodSeclusion;
	if (Args.Num() != (bTreats ? 2 : 1) || (bTreats && !ParseName(Args[1], PathNames, Treated)))
	{
		return false;
	}
	Cultivation.SetActivity(Chosen, Treated);
	Output.Logf(TEXT("Activity: %s."), *FString::Join(Args, TEXT(" ")));
	return true;
}

bool Surroundings(UMurimCultivationSubsystem& Cultivation, const TArray<FString>& Args, FOutputDevice& Output)
{
	EMurimCultivationSurroundings Chosen = EMurimCultivationSurroundings::Ordinary;
	if (Args.Num() != 1 || !ParseName(Args[0], SurroundingsNames, Chosen))
	{
		return false;
	}
	Cultivation.SetSurroundings(Chosen);
	Output.Logf(TEXT("Surroundings: %s."), GetName(Chosen, SurroundingsNames, TEXT("")));
	return true;
}

bool Spend(UMurimCultivationSubsystem& Cultivation, const TArray<FString>& Args, FOutputDevice& Output)
{
	EMurimCultivationPath Path = EMurimCultivationPath::Body;
	double Amount = 0.0;
	if (Args.Num() != 2 || !ParseName(Args[0], PathNames, Path) || !ParseDecimal(Args[1], Amount))
	{
		return false;
	}
	Output.Log(Cultivation.GetModel().TrySpend(Path, Amount) ? TEXT("Spent.")
	                                                         : TEXT("The reserve cannot pay for that."));
	PrintPath(Cultivation, Path, Output);
	return true;
}

bool Sustain(UMurimCultivationSubsystem& Cultivation, const TArray<FString>& Args, FOutputDevice& Output)
{
	EMurimCultivationPath Path = EMurimCultivationPath::Body;
	double DrainPerSecond = 0.0;
	if (Args.Num() != 2 || !ParseName(Args[0], PathNames, Path) || !ParseDecimal(Args[1], DrainPerSecond))
	{
		return false;
	}
	if (const int64 Art = Cultivation.BeginSustainedArtPerSecond(Path, DrainPerSecond))
	{
		Output.Logf(TEXT("Art %lld is held."), Art);
	}
	else
	{
		Output.Log(TEXT("The art cannot begin."));
	}
	PrintPath(Cultivation, Path, Output);
	return true;
}

bool Release(UMurimCultivationSubsystem& Cultivation, const TArray<FString>& Args, FOutputDevice& Output)
{
	int64 Art = 0;
	if (Args.Num() != 1 || !ParseWhole(Args[0], Art))
	{
		return false;
	}
	Output.Log(Cultivation.GetModel().ReleaseSustainedArt(Art) ? TEXT("The art has ended.")
	                                                           : TEXT("No art with that number is held."));
	return true;
}

bool Save(UMurimCultivationSubsystem& Cultivation, const TArray<FString>& Args, FOutputDevice& Output)
{
	if (Args.Num() > 1)
	{
		return false;
	}
	Output.Log(Cultivation.SaveToSlot(Args.IsEmpty() ? DefaultSlot : Args[0]) ? TEXT("Cultivation saved.")
	                                                                          : TEXT("Cultivation was not saved."));
	return true;
}

bool Load(UMurimCultivationSubsystem& Cultivation, const TArray<FString>& Args, FOutputDevice& Output)
{
	if (Args.Num() > 1)
	{
		return false;
	}
	Output.Log(Cultivation.LoadFromSlot(Args.IsEmpty() ? DefaultSlot : Args[0])
	               ? TEXT("Cultivation loaded.")
	               : TEXT("No usable save. Nothing has changed."));
	return true;
}

FConsoleCommandWithWorldArgsAndOutputDeviceDelegate Bind(FCommand Command, const FString& Usage)
{
	return FConsoleCommandWithWorldArgsAndOutputDeviceDelegate::CreateLambda(
	    [Command, Usage](const TArray<FString>& Args, UWorld* World, FOutputDevice& Output)
	    {
		    UMurimCultivationSubsystem* Cultivation = UWorld::GetSubsystem<UMurimCultivationSubsystem>(World);
		    if (!Cultivation)
		    {
			    Output.Log(TEXT("Cultivation needs a running game."));
		    }
		    else if (!Command(*Cultivation, Args, Output))
		    {
			    Output.Logf(TEXT("Usage: Murim.Cultivation.%s"), *Usage);
		    }
	    });
}

const FAutoConsoleCommandWithWorldArgsAndOutputDevice
    ShowCommand(TEXT("Murim.Cultivation.Show"),
                TEXT("Prints rank, step, gate, reserve, drain, injury and method of each path (non-Shipping only)."),
                Bind(&Show, TEXT("Show")), ECVF_Cheat);
const FAutoConsoleCommandWithWorldArgsAndOutputDevice
    TrainCommand(TEXT("Murim.Cultivation.Train"), TEXT("Offers training and prints what was used (non-Shipping only)."),
                 Bind(&Train, TEXT("Train <body|essence|soul> <sessions>")), ECVF_Cheat);
const FAutoConsoleCommandWithWorldArgsAndOutputDevice
    ProveCommand(TEXT("Murim.Cultivation.Prove"), TEXT("Records a demonstration on a path (non-Shipping only)."),
                 Bind(&Prove, TEXT("Prove <body|essence|soul> <glimpse|understanding|embodiment|domain|unity>")),
                 ECVF_Cheat);
const FAutoConsoleCommandWithWorldArgsAndOutputDevice
    BeginCommand(TEXT("Murim.Cultivation.Begin"),
                 TEXT("Begins the trial, or prints what is missing (non-Shipping only)."),
                 Bind(&Begin, TEXT("Begin <body|essence|soul>")), ECVF_Cheat);
const FAutoConsoleCommandWithWorldArgsAndOutputDevice
    ResolveCommand(TEXT("Murim.Cultivation.Resolve"), TEXT("Ends the trial under way (non-Shipping only)."),
                   Bind(&Resolve, TEXT("Resolve <body|essence|soul> <success|failure|overstrain>")), ECVF_Cheat);
const FAutoConsoleCommandWithWorldArgsAndOutputDevice
    MethodsCommand(TEXT("Murim.Cultivation.Methods"),
                   TEXT("Prints the known methods, the catalysts met and the Dao Heart (non-Shipping only)."),
                   Bind(&Methods, TEXT("Methods")), ECVF_Cheat);
const FAutoConsoleCommandWithWorldArgsAndOutputDevice
    LearnCommand(TEXT("Murim.Cultivation.Learn"), TEXT("Learns a method (non-Shipping only)."),
                 Bind(&Learn, TEXT("Learn <") + ListNames(MethodNames) + TEXT(">")), ECVF_Cheat);
const FAutoConsoleCommandWithWorldArgsAndOutputDevice
    SwitchCommand(TEXT("Murim.Cultivation.Switch"),
                  TEXT("Begins to switch to a method, or prints what is missing (non-Shipping only)."),
                  Bind(&Switch, TEXT("Switch <") + ListNames(MethodNames) + TEXT(">")), ECVF_Cheat);
const FAutoConsoleCommandWithWorldArgsAndOutputDevice
    MeetCommand(TEXT("Murim.Cultivation.Meet"), TEXT("Records a catalyst (non-Shipping only)."),
                Bind(&Meet, TEXT("Meet <") + ListNames(CatalystNames) + TEXT(">")), ECVF_Cheat);
const FAutoConsoleCommandWithWorldArgsAndOutputDevice
    EvolveCommand(TEXT("Murim.Cultivation.Evolve"),
                  TEXT("Begins to evolve the practiced method, or prints what is missing (non-Shipping only)."),
                  Bind(&Evolve, TEXT("Evolve <") + ListNames(CatalystNames) + TEXT(">")), ECVF_Cheat);
const FAutoConsoleCommandWithWorldArgsAndOutputDevice
    AbandonCommand(TEXT("Murim.Cultivation.Abandon"), TEXT("Abandons the method change under way (non-Shipping only)."),
                   Bind(&Abandon, TEXT("Abandon <body|essence|soul>")), ECVF_Cheat);
const FAutoConsoleCommandWithWorldArgsAndOutputDevice
    WitnessCommand(TEXT("Murim.Cultivation.Witness"),
                   TEXT("Reports the practice of a path as witnessed (non-Shipping only)."),
                   Bind(&Witness, TEXT("Witness <body|essence|soul>")), ECVF_Cheat);
const FAutoConsoleCommandWithWorldArgsAndOutputDevice
    ActivityCommand(TEXT("Murim.Cultivation.Activity"),
                    TEXT("Sets what the cultivator does while time passes (non-Shipping only)."),
                    Bind(&Activity, TEXT("Activity <combat|lull|rest|circulation|seclusion|reflection>, or "
                                         "<rehabilitation|method> <body|essence|soul>")),
                    ECVF_Cheat);
const FAutoConsoleCommandWithWorldArgsAndOutputDevice
    SurroundingsCommand(TEXT("Murim.Cultivation.Surroundings"),
                        TEXT("Sets what the ground gives to training and circulation (non-Shipping only)."),
                        Bind(&Surroundings, TEXT("Surroundings <ordinary|favorable|thin>")), ECVF_Cheat);
const FAutoConsoleCommandWithWorldArgsAndOutputDevice
    SpendCommand(TEXT("Murim.Cultivation.Spend"), TEXT("Spends once from a reserve (non-Shipping only)."),
                 Bind(&Spend, TEXT("Spend <body|essence|soul> <amount>")), ECVF_Cheat);
const FAutoConsoleCommandWithWorldArgsAndOutputDevice
    SustainCommand(TEXT("Murim.Cultivation.Sustain"),
                   TEXT("Begins an art that drains a reserve and prints its number (non-Shipping only)."),
                   Bind(&Sustain, TEXT("Sustain <body|essence|soul> <drain per second>")), ECVF_Cheat);
const FAutoConsoleCommandWithWorldArgsAndOutputDevice ReleaseCommand(TEXT("Murim.Cultivation.Release"),
                                                                     TEXT("Releases a held art (non-Shipping only)."),
                                                                     Bind(&Release, TEXT("Release <number>")),
                                                                     ECVF_Cheat);
const FAutoConsoleCommandWithWorldArgsAndOutputDevice SaveCommand(TEXT("Murim.Cultivation.Save"),
                                                                  TEXT("Saves the three paths (non-Shipping only)."),
                                                                  Bind(&Save, TEXT("Save [slot]")), ECVF_Cheat);
const FAutoConsoleCommandWithWorldArgsAndOutputDevice LoadCommand(TEXT("Murim.Cultivation.Load"),
                                                                  TEXT("Loads the three paths (non-Shipping only)."),
                                                                  Bind(&Load, TEXT("Load [slot]")), ECVF_Cheat);
} // namespace MurimCultivationCommands

#endif // !UE_BUILD_SHIPPING
