#include "MurimCultivationMethods.h"

namespace
{
using EMethod = EMurimCultivationMethod;
using EPath = EMurimCultivationPath;
using EStyle = EMurimMethodStyle;
using EGrade = EMurimMethodGrade;
using ECatalyst = EMurimEvolutionCatalyst;
using ENature = EMurimTraitNature;

// In the order of the enumerations, which the lookups rely on.
constexpr FMurimMethodEntry Methods[MurimCultivation::MethodCount] = {
    {EMethod::RiverPoleLoadBreath, EPath::Body, EStyle::Orthodox, EGrade::Common, TEXT("River-Pole Load Breath"), {}},
    {EMethod::BellowsIronInnerFurnace,
     EPath::Body,
     EStyle::SelfReliant,
     EGrade::Common,
     TEXT("Bellows-Iron Inner Furnace"),
     {}},
    {EMethod::SaltScourBonePressure,
     EPath::Body,
     EStyle::Unorthodox,
     EGrade::Sect,
     TEXT("Salt-Scour Bone Pressure"),
     {TEXT("Brine-Hard Strike"), ENature::Burst}},
    {EMethod::LanternSteadyingCurrent,
     EPath::Essence,
     EStyle::Orthodox,
     EGrade::Common,
     TEXT("Lantern-Steadying Current"),
     {}},
    {EMethod::SealedHearthCirculation,
     EPath::Essence,
     EStyle::SelfReliant,
     EGrade::Sect,
     TEXT("Sealed-Hearth Circulation"),
     {TEXT("Banked Ember"), ENature::Sustained}},
    {EMethod::UndertowSiphonVerse,
     EPath::Essence,
     EStyle::Unorthodox,
     EGrade::Sect,
     TEXT("Undertow Siphon Verse"),
     {TEXT("Jagged Undertow"), ENature::Burst}},
    {EMethod::BellThroughMarketListening,
     EPath::Soul,
     EStyle::Orthodox,
     EGrade::Common,
     TEXT("Bell-Through-Market Listening"),
     {}},
    {EMethod::StoneAnchorMind,
     EPath::Soul,
     EStyle::SelfReliant,
     EGrade::Sect,
     TEXT("Stone-Anchor Mind"),
     {TEXT("Unmoved Stone"), ENature::Sustained}},
    {EMethod::SunkenChasmEchoWatch,
     EPath::Soul,
     EStyle::Unorthodox,
     EGrade::Sect,
     TEXT("Sunken-Chasm Echo Watch"),
     {TEXT("Chasm-Sharp Edge"), ENature::Burst}}};

// Each step has one sustained and one burst route, so no place decides alone what a method can become.
constexpr FMurimCatalystEntry Catalysts[MurimCultivation::CatalystCount] = {
    {ECatalyst::RedleafWaterfallStair,
     EPath::Body,
     EGrade::Common,
     TEXT("Shifting loads on a Redleaf waterfall stair"),
     {TEXT("Unhurried Load"), ENature::Sustained}},
    {ECatalyst::SaltwindGalePier,
     EPath::Body,
     EGrade::Common,
     TEXT("Shifting loads on a Saltwind pier in a gale"),
     {TEXT("Gale-Snap Footing"), ENature::Burst}},
    {ECatalyst::RimePeakFreezeThaw,
     EPath::Body,
     EGrade::Sect,
     TEXT("Freeze and thaw on Rime Peak"),
     {TEXT("Frost-Slow Marrow"), ENature::Sustained}},
    {ECatalyst::SunkenCourtChasmFooting,
     EPath::Body,
     EGrade::Sect,
     TEXT("Heavy footing in the Sunken Court chasm"),
     {TEXT("Chasm-Drop Heel"), ENature::Burst}},
    {ECatalyst::WidowsSpanLoadPoints,
     EPath::Body,
     EGrade::Grand,
     TEXT("Balance across every load point of Widow's Span"),
     {TEXT("Span-Borne Frame"), ENature::Sustained}},
    {ECatalyst::ThreadPassRockfall,
     EPath::Body,
     EGrade::Grand,
     TEXT("A rockfall met with every joint at Thread Pass"),
     {TEXT("Rockfall Release"), ENature::Burst}},
    {ECatalyst::ShuangjinTidalCurrents,
     EPath::Essence,
     EGrade::Common,
     TEXT("Circulation across Shuangjin's tidal currents"),
     {TEXT("Tide-Long Breath"), ENature::Sustained}},
    {ECatalyst::PeachValeThermalSpring,
     EPath::Essence,
     EGrade::Common,
     TEXT("Circulation in a Peach Vale thermal spring"),
     {TEXT("Spring-Boil Surge"), ENature::Burst}},
    {ECatalyst::MirrorPoolsReflections,
     EPath::Essence,
     EGrade::Sect,
     TEXT("Dual currents across the reflections of Mirror Pools"),
     {TEXT("Still-Water Return"), ENature::Sustained}},
    {ECatalyst::CloudstepWindShear,
     EPath::Essence,
     EGrade::Sect,
     TEXT("Dual currents in the wind shear of Cloudstep Hall"),
     {TEXT("Shear-Edge Turn"), ENature::Burst}},
    {ECatalyst::HeavensLockConfluence,
     EPath::Essence,
     EGrade::Grand,
     TEXT("Harmony with the confluence at Heaven's Lock"),
     {TEXT("Lock-Steady Flow"), ENature::Sustained}},
    {ECatalyst::RimePeakUpperStorms,
     EPath::Essence,
     EGrade::Grand,
     TEXT("Harmony with the upper storms of Rime Peak"),
     {TEXT("Stormhead Release"), ENature::Burst}},
    {ECatalyst::LanternWardDuskMarket,
     EPath::Soul,
     EGrade::Common,
     TEXT("One cadence held through Lantern Ward's dusk market"),
     {TEXT("Held Cadence"), ENature::Sustained}},
    {ECatalyst::FoxgloveWoodMist,
     EPath::Soul,
     EGrade::Common,
     TEXT("One cadence found in the mist of Foxglove Wood"),
     {TEXT("Mist-Parting Glance"), ENature::Burst}},
    {ECatalyst::SnowmeltAbbeyEchoes,
     EPath::Soul,
     EGrade::Sect,
     TEXT("Living intent told from echoes at Snowmelt Abbey"),
     {TEXT("Snow-Quiet Intent"), ENature::Sustained}},
    {ECatalyst::SunkenCourtQuietVaults,
     EPath::Soul,
     EGrade::Sect,
     TEXT("Living intent told from echoes in the Sunken Court vaults"),
     {TEXT("Vault-Breaking Call"), ENature::Burst}},
    {ECatalyst::CitywidePerception,
     EPath::Soul,
     EGrade::Grand,
     TEXT("Unbroken clarity across a whole city"),
     {TEXT("City-Wide Stillness"), ENature::Sustained}},
    {ECatalyst::TribulationCalm,
     EPath::Soul,
     EGrade::Grand,
     TEXT("Unbroken clarity in the calm after a tribulation"),
     {TEXT("After-Thunder Clarity"), ENature::Burst}}};
} // namespace

const FMurimMethodEntry* MurimCultivation::FindMethod(EMurimCultivationMethod Method)
{
	const int32 Number = static_cast<int32>(Method);
	return Number >= 1 && Number <= MethodCount ? &Methods[Number - 1] : nullptr;
}

const FMurimCatalystEntry* MurimCultivation::FindCatalyst(EMurimEvolutionCatalyst Catalyst)
{
	const int32 Number = static_cast<int32>(Catalyst);
	return Number >= 1 && Number <= CatalystCount ? &Catalysts[Number - 1] : nullptr;
}

const TCHAR* MurimCultivation::GetGradeName(EMurimMethodGrade Grade)
{
	static constexpr const TCHAR* Names[] = {TEXT("Common"), TEXT("Sect"), TEXT("Grand"), TEXT("Supreme")};
	return Names[static_cast<int32>(Grade)];
}

const TCHAR* MurimCultivation::GetStyleName(EMurimMethodStyle Style)
{
	static constexpr const TCHAR* Names[] = {TEXT("Orthodox"), TEXT("Self-Reliant"), TEXT("Unorthodox")};
	return Names[static_cast<int32>(Style)];
}
